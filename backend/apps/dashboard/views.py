"""Role home screens and the admin panel API (MASTER_PROMPT 7.2, Phase 8)."""

from django.db import transaction
from django.db.models import Count, Q
from django.http import Http404
from rest_framework import serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from apps.accounts.models import User
from apps.applink.models import SmsMessage
from apps.applink.serializers import SmsMessageSerializer
from apps.billing import ledger
from apps.billing.models import Bill, Payment
from apps.billing.serializers import BillSerializer
from apps.bookings.live import live_for
from apps.bookings.models import Booking
from apps.bookings.serializers import BookingSerializer
from apps.core import timeutil
from apps.core.audit import audit
from apps.core.exceptions import DomainError, validation_error
from apps.core.models import AuditLog
from apps.core.permissions import IsAdminRole, IsFarmer, IsOwner
from apps.core.views import _subscription_dict
from apps.notifications.models import Notification
from apps.pumps.models import Pump
from apps.pumps.serializers import PumpSerializer
from apps.subscriptions import services as subscription_services
from apps.subscriptions.models import Subscription

UPCOMING = ("requested", "confirmed", "running", "paused")
LIVE = ("confirmed", "running", "paused")


def _unread(user) -> int:
    return Notification.objects.filter(user=user, read_at__isnull=True).count()


def _bookings():
    return Booking.objects.select_related("pump", "farmer", "plot", "bill")


# --- farmer ----------------------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([IsFarmer])
def farmer_dashboard(request):
    user = request.user
    today = timeutil.today()
    mine = _bookings().filter(farmer=user)
    nxt = (mine.filter(status__in=("running", "paused")).order_by("slot_start").first()
           or mine.filter(status__in=UPCOMING, date__gte=today, slot_end__gt=timeutil.now())
           .order_by("slot_start").first())
    live = live_for(nxt) if nxt and nxt.date == today and nxt.status in LIVE else None

    to_answer = list(Bill.objects.select_related("booking", "pump", "farmer")
                     .filter(farmer=user, status__in=("pending", "kept")).order_by("issued_at", "id"))
    rows, _, _, _ = ledger.compute(Q(farmer=user), Q(farmer=user))
    return Response({
        "next_booking": BookingSerializer(nxt).data if nxt else None,
        "live": live,
        "bills_to_answer": BillSerializer(to_answer, many=True, context={"paid_bill_ids": set()}).data,
        "ledger": rows,
        "unread": _unread(user),
    })


# --- owner --------------------------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([IsOwner])
def owner_dashboard(request):
    user = request.user
    today = timeutil.today()
    pumps = Pump.objects.select_related("owner", "owner__subscription").filter(owner=user).order_by("name", "id")
    day = list(_bookings().filter(pump__owner=user, date=today).order_by("slot_start", "id"))
    running = _bookings().filter(pump__owner=user, status__in=("running", "paused")).order_by("slot_start").first()
    dues = ledger.dues_rows(user)
    sub, _ = Subscription.objects.get_or_create(owner=user)
    return Response({
        "pumps": PumpSerializer(pumps, many=True).data,
        "today": BookingSerializer(day, many=True).data,
        "running": live_for(running) if running else None,
        "requests_count": Booking.objects.filter(pump__owner=user, status="requested").count(),
        "disputes_count": Bill.objects.filter(pump__owner=user, status="disputed").count(),
        "pending_bills_count": Bill.objects.filter(pump__owner=user, status="pending").count(),
        "dues_total_taka": sum(max(0, r["balance_taka"]) for r in dues),
        "claimed_payments_count": Payment.objects.filter(pump__owner=user, status="farmer_claimed").count(),
        "subscription": _subscription_dict(sub),
        "unread": _unread(user),
    })


# --- admin ----------------------------------------------------------------------------------------------

class AdminPage(PageNumberPagination):
    page_size = 50


def _paged(request, qs, serializer_cls) -> Response:
    pager = AdminPage()
    page = pager.paginate_queryset(qs, request)
    return pager.get_paginated_response(serializer_cls(page, many=True).data)


class AdminUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "phone", "role", "name", "language", "is_banglalink", "is_active", "date_joined"]
        read_only_fields = fields


class AuditSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = ["id", "created_at", "actor_name", "action", "object_type", "object_id", "before", "after",
                  "source"]
        read_only_fields = fields

    def get_actor_name(self, obj) -> str:
        return obj.actor.name if obj.actor_id and obj.actor else ""


def _counts(qs, field, keys) -> dict:
    found = {row[field]: row["n"] for row in qs.order_by().values(field).annotate(n=Count("id"))}
    return {k: found.get(k, 0) for k in keys}


@api_view(["GET"])
@permission_classes([IsAdminRole])
def admin_stats(request):
    sms = SmsMessage.objects
    return Response({
        "users": _counts(User.objects.all(), "role", ("farmer", "owner", "admin")),
        "pumps": Pump.objects.count(),
        "bookings_today": Booking.objects.filter(date=timeutil.today()).count(),
        "bills_by_status": _counts(Bill.objects.all(), "status", Bill.Status.values),
        "sms": {
            "sent": sms.filter(direction="out", status="sent").count(),
            "failed": sms.filter(direction="out", status="failed").count(),
            "received": sms.filter(direction="in").count(),
        },
        "subscriptions": _counts(Subscription.objects.all(), "status", ("REGISTERED", "PENDING", "UNREGISTERED")),
        "applink_base_size": subscription_services.base_size(),
    })


@api_view(["GET"])
@permission_classes([IsAdminRole])
def admin_users(request):
    qs = User.objects.order_by("-date_joined", "-id")
    p = request.query_params
    if p.get("role"):
        qs = qs.filter(role=p["role"])
    if p.get("q"):
        q = p["q"].strip()
        qs = qs.filter(Q(name__icontains=q) | Q(phone__icontains=q.lstrip("+").lstrip("0")))
    return _paged(request, qs, AdminUserSerializer)


@api_view(["PATCH"])
@permission_classes([IsAdminRole])
def admin_user_detail(request, pk):
    user = User.objects.filter(pk=pk).first()
    if user is None:
        raise Http404
    if "is_active" not in request.data or not isinstance(request.data["is_active"], bool):
        raise validation_error({"is_active": ["required"]})
    active = request.data["is_active"]
    if user.pk == request.user.pk and not active:
        raise DomainError("cannot_deactivate_self", "You cannot deactivate your own account.", status=409)
    with transaction.atomic():
        before = {"is_active": user.is_active}
        user.is_active = active
        user.save(update_fields=["is_active"])
        audit(request.user, "user.activate" if active else "user.deactivate", user, before,
              {"is_active": active}, source="admin")
    return Response(AdminUserSerializer(user).data)


@api_view(["GET"])
@permission_classes([IsAdminRole])
def admin_pumps(request):
    qs = Pump.objects.select_related("owner", "owner__subscription").order_by("name", "id")
    return _paged(request, qs, PumpSerializer)


@api_view(["GET"])
@permission_classes([IsAdminRole])
def admin_sms(request):
    qs = SmsMessage.objects.select_related("user").order_by("-created_at", "-id")
    phone = (request.query_params.get("phone") or "").strip()
    if phone:
        digits = "".join(ch for ch in phone if ch.isdigit())
        qs = qs.filter(phone__contains=digits.lstrip("0") if digits.startswith("0") else digits)
    return _paged(request, qs, SmsMessageSerializer)


@api_view(["GET"])
@permission_classes([IsAdminRole])
def admin_audit(request):
    qs = AuditLog.objects.select_related("actor").order_by("-created_at", "-id")
    return _paged(request, qs, AuditSerializer)
