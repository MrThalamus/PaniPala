"""DB-based rate limits (no Redis), MASTER_PROMPT 7.2.

OTP request: max 1 per 60 s and 5 per hour per phone, 20 per hour per IP.
"""

from datetime import timedelta

from .exceptions import DomainError

PHONE_MIN_INTERVAL = timedelta(seconds=60)
PHONE_PER_HOUR = 5
IP_PER_HOUR = 20
HOUR = timedelta(hours=1)


def client_ip(request) -> str | None:
    """First X-Forwarded-For hop (set by our own Nginx), else REMOTE_ADDR."""
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    ip = forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR", "")
    return ip or None


def _limited(retry_after_seconds: float) -> DomainError:
    retry_after = max(1, int(retry_after_seconds + 0.999))
    return DomainError("rate_limited", "Too many requests. Please wait and try again.", status=429,
                       fields={"retry_after": retry_after})


def check_otp_request(phone: str, ip: str | None, now) -> None:
    from apps.accounts.models import OtpRequest

    hour_ago = now - HOUR
    by_phone = OtpRequest.objects.filter(phone=phone, created_at__gt=hour_ago).order_by("created_at")
    last = by_phone.last()
    if last is not None and now - last.created_at < PHONE_MIN_INTERVAL:
        raise _limited((last.created_at + PHONE_MIN_INTERVAL - now).total_seconds())
    if by_phone.count() >= PHONE_PER_HOUR:
        oldest = by_phone.first()
        raise _limited((oldest.created_at + HOUR - now).total_seconds())
    if ip:
        by_ip = OtpRequest.objects.filter(ip=ip, created_at__gt=hour_ago).order_by("created_at")
        if by_ip.count() >= IP_PER_HOUR:
            raise _limited((by_ip.first().created_at + HOUR - now).total_seconds())
