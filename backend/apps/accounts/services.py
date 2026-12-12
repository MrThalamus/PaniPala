"""Auth services: OTP login, registration, admin login, profile (MASTER_PROMPT 7.2, R12)."""

from datetime import timedelta

from django.contrib.auth import authenticate
from django.core import signing
from django.db import IntegrityError, transaction
from rest_framework_simplejwt.tokens import RefreshToken

from apps.applink.base import ApplinkError, ApplinkUnavailable
from apps.applink.client import get_client
from apps.core import timeutil
from apps.core.audit import audit
from apps.core.exceptions import DomainError, validation_error
from apps.core.phone import is_banglalink, normalize_phone
from apps.core.throttles import check_otp_request
from apps.subscriptions.models import Subscription

from .models import OtpRequest, User

OTP_SALT = "otp"
SIGNUP_SALT = "signup"
SIGNUP_MAX_AGE = 15 * 60
REGISTER_ROLES = ("farmer", "owner")
LANGUAGES = ("bn", "en")


def _unavailable() -> DomainError:
    return DomainError("applink_unavailable", "The SMS service is not reachable. Please try again.", status=503)


def tokens_for(user: User) -> dict:
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


# --- OTP --------------------------------------------------------------------------------

def request_otp(raw_phone, ip: str | None) -> dict:
    phone = normalize_phone(raw_phone)
    now = timeutil.now()
    check_otp_request(phone, ip, now)
    try:
        res = get_client().otp_request(phone)
    except ApplinkUnavailable:
        raise _unavailable() from None
    except ApplinkError as exc:
        if exc.code == "E1603":
            raise _unavailable() from None
        raise DomainError("otp_request_failed", f"Could not send OTP ({exc.code}).", status=400) from None
    otp = OtpRequest.objects.create(
        phone=phone, reference_no=res["reference_no"][:64],
        expires_at=now + timedelta(seconds=OtpRequest.TTL_SECONDS), ip=ip,
    )
    banglalink = is_banglalink(phone)
    return {
        "request_id": signing.dumps(otp.pk, salt=OTP_SALT),
        "expires_in": OtpRequest.TTL_SECONDS,
        "is_banglalink": banglalink,
        "warning": None if banglalink else "non_banglalink",
    }


def _otp_from_request_id(request_id) -> OtpRequest:
    try:
        pk = signing.loads(str(request_id or ""), salt=OTP_SALT)
        return OtpRequest.objects.get(pk=pk)
    except (signing.BadSignature, OtpRequest.DoesNotExist, TypeError, ValueError):
        raise DomainError("otp_invalid", "Invalid or unknown code request.", status=400) from None


def verify_otp(request_id, code) -> dict:
    code = str(code or "").strip()
    now = timeutil.now()
    with transaction.atomic():
        otp = _otp_from_request_id(request_id)
        otp = OtpRequest.objects.select_for_update().get(pk=otp.pk)
        if otp.verified_at is not None:
            raise DomainError("otp_invalid", "This code was already used.", status=400)
        if otp.attempts >= OtpRequest.MAX_ATTEMPTS:
            raise DomainError("otp_too_many_attempts", "Too many wrong codes. Request a new code.", status=400)
        if now > otp.expires_at:
            raise DomainError("otp_expired", "The code has expired. Request a new code.", status=400)
        otp.attempts += 1
        otp.save(update_fields=["attempts"])

    if not code.isdigit():
        raise DomainError("otp_invalid", "Wrong code.", status=400)
    try:
        res = get_client().otp_verify(otp.reference_no, code)
    except ApplinkUnavailable:
        raise _unavailable() from None
    except ApplinkError as exc:
        if exc.code == "E1603":
            raise _unavailable() from None
        raise validation_error({"code": ["invalid_request"]}) from None
    if not res["ok"]:
        if res["status_code"] == "E1851":
            raise DomainError("otp_expired", "The code has expired. Request a new code.", status=400)
        raise DomainError("otp_invalid", "Wrong code.", status=400)

    otp.verified_at = now
    otp.applink_subscription_status = str(res.get("subscription_status") or "")[:20]
    otp.save(update_fields=["verified_at", "applink_subscription_status"])

    user = User.objects.filter(phone=otp.phone).first()
    if user is None:
        token = signing.dumps({"phone": otp.phone, "otp_id": otp.pk}, salt=SIGNUP_SALT)
        return {"is_new": True, "signup_token": token}
    if not user.is_active:
        raise DomainError("account_disabled", "This account is disabled.", status=403)
    user.otp_verified_at = now  # R12: refreshed on every successful OTP
    user.save(update_fields=["otp_verified_at"])
    return {"is_new": False, **tokens_for(user), "user": user}


# --- registration ---------------------------------------------------------------------------

def register(signup_token, role, name, language) -> tuple[User, dict]:
    try:
        data = signing.loads(str(signup_token or ""), salt=SIGNUP_SALT, max_age=SIGNUP_MAX_AGE)
        otp = OtpRequest.objects.get(pk=data["otp_id"], phone=data["phone"], verified_at__isnull=False)
    except (signing.BadSignature, OtpRequest.DoesNotExist, KeyError, TypeError):
        raise DomainError("signup_token_invalid", "Your verification expired. Please log in again.",
                          status=400) from None

    errors = {}
    role = str(role or "")
    name = str(name or "").strip()
    language = str(language or "bn")
    if role not in REGISTER_ROLES:
        errors["role"] = ["invalid"]
    if not name:
        errors["name"] = ["required"]
    elif len(name) > 80:
        errors["name"] = ["too_long"]
    if language not in LANGUAGES:
        errors["language"] = ["invalid"]
    if errors:
        raise validation_error(errors)

    phone_exists = DomainError("phone_exists", "This number is already registered.", status=409)
    if User.objects.filter(phone=otp.phone).exists():
        raise phone_exists
    try:
        with transaction.atomic():
            user = User.objects.create_user(otp.phone, role=role, name=name, language=language,
                                            otp_verified_at=otp.verified_at)
            if role == "owner":
                Subscription.objects.create(owner=user, status=Subscription.Status.UNREGISTERED)
            audit(user, "user.register", user, {}, {"role": role, "name": name, "language": language})
    except IntegrityError:
        raise phone_exists from None
    return user, tokens_for(user)


# --- admin + profile ----------------------------------------------------------------------------

def admin_login(raw_phone, password, request=None) -> tuple[User, dict]:
    invalid = DomainError("invalid_credentials", "Wrong phone number or password.", status=401)
    try:
        phone = normalize_phone(raw_phone)
    except DomainError:
        raise invalid from None
    user = authenticate(request, username=phone, password=str(password or ""))
    if user is None or user.role != User.Role.ADMIN or not user.is_active:
        raise invalid
    return user, tokens_for(user)


def update_me(user: User, data: dict) -> User:
    errors = {}
    changes = {}
    if "name" in data:
        name = str(data.get("name") or "").strip()
        if not name:
            errors["name"] = ["required"]
        elif len(name) > 80:
            errors["name"] = ["too_long"]
        else:
            changes["name"] = name
    if "language" in data:
        if data.get("language") not in LANGUAGES:
            errors["language"] = ["invalid"]
        else:
            changes["language"] = data["language"]
    if errors:
        raise validation_error(errors)
    if changes:
        before = {k: getattr(user, k) for k in changes}
        for k, v in changes.items():
            setattr(user, k, v)
        user.save(update_fields=list(changes))
        audit(user, "user.update", user, before, changes)
    return user
