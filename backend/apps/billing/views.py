from django.db.models import Q
from django.http import Http404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.accounts.models import User
from apps.accounts.serializers import UserMiniSerializer
from apps.core.exceptions import validation_error
from apps.core.permissions import IsFarmer, IsFarmerOrOwner, IsOwner
from apps.pumps.models import Pump
from apps.pumps.views import valid

from . import ledger, services
from .models import Bill, Payment
from .serializers import (BillSerializer, DisputeSerializer, PaymentInputSerializer, PaymentSerializer,
                          ResolveSerializer)


def scoped_bills(user):
    qs = Bill.objects.select_related("booking", "pump", "farmer")
    if user.role == "farmer":
        return qs.filter(farmer=user)
    if user.role == "owner":
        return qs.filter(pump__owner=user)
    return qs.none()


def get_bill(user, pk) -> Bill:
    bill = scoped_bills(user).filter(pk=pk).first()
    if bill is None:
        raise Http404
    return bill


def _int_param(params, key):
    raw = params.get(key)
    if raw in (None, ""):
        return None
    if not str(raw).isdigit():
        raise validation_error({key: ["invalid"]})
    return int(raw)


def _bill_response(user, pk) -> Response:
    return Response(BillSerializer(get_bill(user, pk)).data)


# --- bills ------------------------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([IsFarmerOrOwner])
def bills(request):
    qs = scoped_bills(request.user)
    p = request.query_params
    if p.get("status"):
        qs = qs.filter(status__in=[s.strip() for s in p["status"].split(",") if s.strip()])
    if (pump := _int_param(p, "pump")) is not None:
        qs = qs.filter(pump_id=pump)
    if (farmer := _int_param(p, "farmer")) is not None:
        qs = qs.filter(farmer_id=farmer)
    rows = list(qs.order_by("-issued_at", "-id"))
    ctx = {"paid_bill_ids": ledger.paid_bill_ids(rows)}
    return Response({"results": BillSerializer(rows, many=True, context=ctx).data})


@api_view(["GET"])
@permission_classes([IsFarmerOrOwner])
def bill_detail(request, pk):
    return _bill_response(request.user, pk)


@api_view(["POST"])
@permission_classes([IsFarmer])
def bill_accept(request, pk):
    services.accept_bill(get_bill(request.user, pk), request.user)
    return _bill_response(request.user, pk)


@api_view(["POST"])
@permission_classes([IsFarmer])
def bill_dispute(request, pk):
    bill = get_bill(request.user, pk)
    data = valid(DisputeSerializer(data=request.data))
    services.dispute_bill(bill, request.user, data["claimed_minutes"], data["reason"])
    return _bill_response(request.user, pk)


@api_view(["POST"])
@permission_classes([IsOwner])
def bill_resolve(request, pk):
    bill = get_bill(request.user, pk)
    data = valid(ResolveSerializer(data=request.data))
    services.resolve_bill(bill, request.user, data["action"], data.get("note", ""))
    return _bill_response(request.user, pk)


# --- payments ------------------------------------------------------------------------------------------

def scoped_payments(user):
    qs = Payment.objects.select_related("pump", "farmer", "recorded_by")
    if user.role == "farmer":
        return qs.filter(farmer=user)
    if user.role == "owner":
        return qs.filter(pump__owner=user)
    return qs.none()


def farmers_of_pump(pump) -> "list[User]":
    """Farmers who ever booked this pump."""
    return list(User.objects.filter(role="farmer", bookings__pump=pump).distinct().order_by("name", "id"))


@api_view(["GET", "POST"])
@permission_classes([IsFarmerOrOwner])
def payments(request):
    user = request.user
    if request.method == "GET":
        qs = scoped_payments(user)
        p = request.query_params
        if (pump := _int_param(p, "pump")) is not None:
            qs = qs.filter(pump_id=pump)
        if (farmer := _int_param(p, "farmer")) is not None:
            qs = qs.filter(farmer_id=farmer)
        if p.get("status"):
            qs = qs.filter(status__in=[s.strip() for s in p["status"].split(",") if s.strip()])
        return Response({"results": PaymentSerializer(qs.order_by("-created_at", "-id"), many=True).data})

    data = valid(PaymentInputSerializer(data=request.data))
    if user.role == "owner":
        pump = Pump.objects.filter(pk=data["pump_id"], owner=user).first()
        errors = {}
        if pump is None:
            errors["pump_id"] = ["does_not_exist"]
        farmer = None
        if "farmer_id" not in data:
            errors["farmer_id"] = ["required"]
        elif pump is not None:
            farmer = next((f for f in farmers_of_pump(pump) if f.pk == data["farmer_id"]), None)
            if farmer is None:
                errors["farmer_id"] = ["does_not_exist"]
        if errors:
            raise validation_error(errors)
        payment, duplicate = services.record_payment(
            user, pump, farmer, data["amount_taka"], data["method"], data.get("bkash_trx_id", ""),
            data.get("note", ""), data.get("client_uuid"))
        return Response(PaymentSerializer(payment).data, status=200 if duplicate else 201)

    # farmer: "I paid" claim at a pump they booked
    pump = Pump.objects.filter(pk=data["pump_id"], bookings__farmer=user).distinct().first()
    if pump is None:
        raise validation_error({"pump_id": ["does_not_exist"]})
    payment = services.claim_payment(user, pump, data["amount_taka"], data["method"], data.get("bkash_trx_id", ""),
                                     data.get("note", ""))
    return Response(PaymentSerializer(payment).data, status=201)


def _owner_payment(user, pk) -> Payment:
    p = scoped_payments(user).filter(pk=pk).first()
    if p is None:
        raise Http404
    return p


@api_view(["POST"])
@permission_classes([IsOwner])
def payment_confirm(request, pk):
    p = services.decide_claim(_owner_payment(request.user, pk), request.user, confirm=True)
    return Response(PaymentSerializer(p).data)


@api_view(["POST"])
@permission_classes([IsOwner])
def payment_reject(request, pk):
    p = services.decide_claim(_owner_payment(request.user, pk), request.user, confirm=False)
    return Response(PaymentSerializer(p).data)


@api_view(["GET"])
@permission_classes([IsOwner])
def pump_farmers(request, pk):
    pump = Pump.objects.filter(pk=pk, owner=request.user).first()
    if pump is None:
        raise Http404
    return Response({"results": UserMiniSerializer(farmers_of_pump(pump), many=True).data})


# --- ledger / dues ---------------------------------------------------------------------------------------

@api_view(["GET"])
@permission_classes([IsFarmerOrOwner])
def ledger_view(request):
    user = request.user
    p = request.query_params
    if user.role == "farmer":
        rows, paid, bills_by, pays_by = ledger.compute(Q(farmer=user), Q(farmer=user))
        return Response({"rows": rows, "entries": ledger.entries(bills_by, pays_by, paid)})
    q_b, q_p = Q(pump__owner=user), Q(pump__owner=user)
    pump, farmer = _int_param(p, "pump"), _int_param(p, "farmer")
    if pump is not None:
        q_b &= Q(pump_id=pump)
        q_p &= Q(pump_id=pump)
    if farmer is not None:
        q_b &= Q(farmer_id=farmer)
        q_p &= Q(farmer_id=farmer)
    rows, paid, bills_by, pays_by = ledger.compute(q_b, q_p)
    body = {"rows": rows}
    if pump is not None and farmer is not None:
        body["entries"] = ledger.entries(bills_by, pays_by, paid)
    return Response(body)


@api_view(["GET"])
@permission_classes([IsOwner])
def dues(request):
    return Response({"results": ledger.dues_rows(request.user, _int_param(request.query_params, "pump"))})


@api_view(["POST"])
@permission_classes([IsOwner])
def dues_remind(request):
    errors = {}
    pump_id, farmer_id = request.data.get("pump_id"), request.data.get("farmer_id")
    pump = Pump.objects.filter(pk=pump_id, owner=request.user).first() if str(pump_id).isdigit() else None
    if pump is None:
        errors["pump_id"] = ["does_not_exist"]
    farmer = User.objects.filter(pk=farmer_id, role="farmer").first() if str(farmer_id).isdigit() else None
    if farmer is None:
        errors["farmer_id"] = ["does_not_exist"]
    if errors:
        raise validation_error(errors)
    services.remind_dues(request.user, pump, farmer)
    return Response({"ok": True})
