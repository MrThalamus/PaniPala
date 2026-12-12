from datetime import date as date_cls

from django.http import Http404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.core import timeutil
from apps.core.exceptions import validation_error
from apps.core.permissions import IsFarmer, IsFarmerOrOwner, IsOwner
from apps.pumps.models import Plot, Pump
from apps.pumps.views import valid

from . import services
from .live import live_for
from .models import Booking
from .serializers import (BookingCreateSerializer, BookingDetailSerializer, BookingSerializer,
                          TurnEventInputSerializer)

UPCOMING_STATUSES = ("requested", "confirmed", "running", "paused")


def scoped_bookings(user):
    qs = Booking.objects.select_related("pump", "farmer", "plot", "bill")
    if user.role == "farmer":
        return qs.filter(farmer=user)
    if user.role == "owner":
        return qs.filter(pump__owner=user)
    return qs.none()


def get_booking(user, pk) -> Booking:
    b = scoped_bookings(user).filter(pk=pk).first()
    if b is None:
        raise Http404
    return b


def _filter(qs, params):
    if params.get("date"):
        try:
            qs = qs.filter(date=date_cls.fromisoformat(params["date"]))
        except ValueError:
            raise validation_error({"date": ["invalid"]}) from None
    if params.get("status"):
        qs = qs.filter(status__in=[s.strip() for s in params["status"].split(",") if s.strip()])
    if params.get("pump"):
        if not str(params["pump"]).isdigit():
            raise validation_error({"pump": ["invalid"]})
        qs = qs.filter(pump_id=int(params["pump"]))
    if params.get("upcoming") in ("1", "true"):
        qs = qs.filter(date__gte=timeutil.today(), status__in=UPCOMING_STATUSES)
    return qs


@api_view(["GET", "POST"])
@permission_classes([IsFarmerOrOwner])
def bookings(request):
    if request.method == "POST":
        if request.user.role != "farmer":
            raise PermissionDenied
        data = valid(BookingCreateSerializer(data=request.data))
        pump = Pump.objects.select_related("owner").filter(pk=data["pump_id"], is_active=True).first()
        plot = Plot.objects.filter(pk=data["plot_id"], farmer=request.user).first()
        errors = {}
        if pump is None:
            errors["pump_id"] = ["does_not_exist"]
        if plot is None:
            errors["plot_id"] = ["does_not_exist"]
        if errors:
            raise validation_error(errors)
        b = services.create_booking(request.user, pump, plot, data["date"], data["slot_no"])
        return Response(BookingSerializer(get_booking(request.user, b.pk)).data, status=201)

    qs = _filter(scoped_bookings(request.user), request.query_params)
    if request.query_params.get("status") == "requested":
        qs = qs.order_by("-is_priority", "date", "slot_no", "id")  # owner inbox: priority first (6.4)
    else:
        qs = qs.order_by("date", "slot_no", "id")
    return Response({"results": BookingSerializer(qs, many=True).data})


@api_view(["GET"])
@permission_classes([IsFarmerOrOwner])
def booking_detail(request, pk):
    return Response(BookingDetailSerializer(get_booking(request.user, pk)).data)


def _action_response(user, b) -> Response:
    return Response(BookingSerializer(get_booking(user, b.pk)).data)


@api_view(["POST"])
@permission_classes([IsOwner])
def confirm(request, pk):
    b = services.confirm_booking(get_booking(request.user, pk), request.user)
    return _action_response(request.user, b)


@api_view(["POST"])
@permission_classes([IsOwner])
def remove(request, pk):
    b = services.remove_booking(get_booking(request.user, pk), request.user, str(request.data.get("reason") or ""))
    return _action_response(request.user, b)


@api_view(["POST"])
@permission_classes([IsFarmer])
def cancel(request, pk):
    b = services.cancel_booking(get_booking(request.user, pk), request.user)
    return _action_response(request.user, b)


@api_view(["POST"])
@permission_classes([IsOwner])
def no_show(request, pk):
    b = services.no_show(get_booking(request.user, pk), request.user)
    return _action_response(request.user, b)


@api_view(["GET"])
@permission_classes([IsFarmerOrOwner])
def live(request, pk):
    return Response(live_for(get_booking(request.user, pk)))


@api_view(["POST"])
@permission_classes([IsFarmerOrOwner])
def sync(request):
    """Offline outbox: process queued actions in order (core/sync.py)."""
    from apps.core.sync import process

    return Response({"results": process(request.user, request.data.get("actions"))})


@api_view(["POST"])
@permission_classes([IsOwner])
def events(request, pk):
    b = get_booking(request.user, pk)
    data = valid(TurnEventInputSerializer(data=request.data))
    b, duplicate = services.turn_event(
        b, request.user, data["type"], reason=data.get("reason", ""), note=data.get("note", ""),
        device_time=data.get("device_time"), client_uuid=data.get("client_uuid"),
    )
    return Response({**live_for(get_booking(request.user, b.pk)), "duplicate": duplicate})
