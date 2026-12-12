from datetime import date

from django.db.models import Q
from django.http import Http404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core import timeutil
from apps.core.exceptions import validation_error
from apps.core.permissions import IsFarmer, IsFarmerOrOwner, IsOwner

from . import services
from .models import Plot, Pump
from .serializers import PlotSerializer, PumpSerializer
from .slots import slots_for


def valid(serializer) -> dict:
    """Validate a DRF serializer; errors become validation_error with per-field codes
    (e.g. {"hourly_rate": ["max_value"]}) so the UI can translate them."""
    if not serializer.is_valid():
        fields = {}
        for field, errs in serializer.errors.items():
            items = errs if isinstance(errs, list) else [errs]
            fields[field] = [getattr(e, "code", "invalid") for e in items]
        raise validation_error(fields)
    return serializer.validated_data


def visible_pumps(user):
    """Farmers: active pumps. Owners: their own pumps. Admins: all."""
    qs = Pump.objects.select_related("owner", "owner__subscription")
    if user.role == "farmer":
        return qs.filter(is_active=True)
    if user.role == "owner":
        return qs.filter(owner=user)
    return qs


def _get_pump(user, pk) -> Pump:
    pump = visible_pumps(user).filter(pk=pk).first()
    if pump is None:
        raise Http404
    return pump


def _parse_date(raw) -> date:
    if not raw:
        return timeutil.today()
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise validation_error({"date": ["invalid"]}) from None


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def pumps(request):
    if request.method == "POST":
        if request.user.role != "owner":
            raise PermissionDenied
        data = valid(PumpSerializer(data=request.data))
        pump = services.create_pump(request.user, dict(data))
        pump = visible_pumps(request.user).get(pk=pump.pk)
        return Response(PumpSerializer(pump).data, status=201)

    qs = visible_pumps(request.user)
    q = (request.query_params.get("q") or "").strip()
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(village__icontains=q) | Q(upazila__icontains=q))
    return Response({"results": PumpSerializer(qs.order_by("name", "id"), many=True).data})


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def pump_detail(request, pk):
    pump = _get_pump(request.user, pk)
    if request.method == "PATCH":
        if request.user.role != "owner":
            raise PermissionDenied
        data = valid(PumpSerializer(pump, data=request.data, partial=True))
        services.update_pump(pump, request.user, dict(data))
        pump = _get_pump(request.user, pk)
    return Response(PumpSerializer(pump).data)


@api_view(["GET"])
@permission_classes([IsFarmerOrOwner])
def pump_slots(request, pk):
    pump = _get_pump(request.user, pk)
    d = _parse_date(request.query_params.get("date"))
    return Response({"date": d.isoformat(), "slots": slots_for(pump, d, request.user)})


@api_view(["GET"])
@permission_classes([IsOwner])
def pump_day(request, pk):
    """Owner's day sheet: all bookings of the day (any status) by slot + the running turn."""
    from apps.bookings.models import Booking
    from apps.bookings.serializers import BookingSerializer

    pump = _get_pump(request.user, pk)
    d = _parse_date(request.query_params.get("date"))
    day = (Booking.objects.select_related("pump", "farmer", "plot", "bill")
           .filter(pump=pump, date=d).order_by("slot_no", "id"))
    running = Booking.objects.filter(pump=pump, status__in=("running", "paused")).values_list("pk", flat=True).first()
    return Response({"date": d.isoformat(), "bookings": BookingSerializer(day, many=True).data,
                     "running_booking_id": running})


# --- plots (farmer only) ---------------------------------------------------------------------

def _plot_context(farmer) -> dict:
    ids = Plot.objects.filter(farmer=farmer).order_by("id").values_list("id", flat=True)
    return {"plot_numbers": {pk: i for i, pk in enumerate(ids, start=1)}}


@api_view(["GET", "POST"])
@permission_classes([IsFarmer])
def plots(request):
    if request.method == "POST":
        data = valid(PlotSerializer(data=request.data))
        plot = services.create_plot(request.user, dict(data))
        return Response(PlotSerializer(plot, context=_plot_context(request.user)).data, status=201)
    qs = Plot.objects.filter(farmer=request.user).select_related("pump").order_by("id")
    return Response({"results": PlotSerializer(qs, many=True, context=_plot_context(request.user)).data})


@api_view(["PATCH", "DELETE"])
@permission_classes([IsFarmer])
def plot_detail(request, pk):
    plot = Plot.objects.filter(farmer=request.user, pk=pk).select_related("pump").first()
    if plot is None:
        raise Http404
    if request.method == "DELETE":
        services.delete_plot(plot, request.user)
        return Response(status=204)
    data = valid(PlotSerializer(plot, data=request.data, partial=True))
    plot = services.update_plot(plot, request.user, dict(data))
    return Response(PlotSerializer(plot, context=_plot_context(request.user)).data)
