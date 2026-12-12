from functools import wraps

from django.conf import settings
from django.http import Http404
from django.utils import timezone
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .exceptions import DomainError, validation_error
from .phone import normalize_phone, to_applink


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def health(request):
    return Response(
        {
            "status": "ok",
            "applink_mode": settings.APPLINK_MODE,
            "time": timezone.localtime().isoformat(timespec="seconds"),
        }
    )


# --- dev tools (DEV_TOOLS_ENABLED=1 only; 404 otherwise) ---------------------------------------

def dev_only(methods):
    def decorator(fn):
        @api_view(methods)
        @authentication_classes([])
        @permission_classes([AllowAny])
        @wraps(fn)
        def view(request, *args, **kwargs):
            if not settings.DEV_TOOLS_ENABLED:
                raise Http404
            return fn(request, *args, **kwargs)

        return view

    return decorator


def _subscription_dict(sub) -> dict:
    return {
        "status": sub.status,
        "frequency": sub.frequency,
        "last_charged_date": sub.last_charged_date,
        "last_charged_amount": sub.last_charged_amount,
        "last_notified_at": timezone.localtime(sub.last_notified_at).isoformat() if sub.last_notified_at else None,
        "price_taka": settings.OWNER_PLAN_PRICE_TAKA,
    }


@dev_only(["GET"])
def dev_sms(request):
    from apps.applink.models import SmsMessage
    from apps.applink.serializers import SmsMessageSerializer

    qs = SmsMessage.objects.select_related("user").order_by("-created_at", "-id")
    phone = (request.query_params.get("phone") or "").strip()
    if phone:
        try:
            phone = normalize_phone(phone)
        except DomainError:
            pass  # partial input: substring search below
        qs = qs.filter(phone__contains=phone)
    return Response({"results": SmsMessageSerializer(qs[:100], many=True).data})


@dev_only(["POST"])
def dev_sms_inbound(request):
    from apps.applink.webhooks import process_inbound_sms

    message = str(request.data.get("message") or "").strip()
    if not message:
        raise validation_error({"message": ["required"]})
    phone = normalize_phone(request.data.get("phone"))
    return Response({"reply": process_inbound_sms(phone, message)})


@dev_only(["POST"])
def dev_subscription_notify(request):
    from apps.applink.base import log_call
    from apps.applink.webhooks import handle_subscription_notify

    phone = normalize_phone(request.data.get("phone"))
    status = str(request.data.get("status") or "").upper()
    if status not in ("REGISTERED", "UNREGISTERED", "PENDING"):
        raise validation_error({"status": ["invalid"]})
    payload = {
        "timeStamp": timezone.localtime().strftime("%Y%m%d%H%M%S"), "version": "1.0",
        "applicationId": settings.APPLINK_APP_ID or "APP_MOCK", "password": "***",
        "subscriberId": to_applink(phone), "frequency": "monthly", "status": status,
    }
    sub = handle_subscription_notify(payload)
    log_call(request.path, settings.APPLINK_MODE, payload, {"statusCode": "S1000", "statusDetail": "Success"},
             http_status=200 if sub else 404, status_code="S1000" if sub else "",
             error="" if sub else "not an owner", direction="inbound")
    if sub is None:
        raise DomainError("not_found", "No pump owner with this phone.", status=404)
    return Response(_subscription_dict(sub))


@dev_only(["POST"])
def dev_run_jobs(request):
    from .jobs import run_all

    return Response(run_all())
