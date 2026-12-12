from django.http import Http404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.core.exceptions import validation_error
from apps.core.permissions import IsFarmerOrOwner

from .models import Bill
from .serializers import BillSerializer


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
    return Response({"results": BillSerializer(qs.order_by("-issued_at", "-id"), many=True).data})


@api_view(["GET"])
@permission_classes([IsFarmerOrOwner])
def bill_detail(request, pk):
    return Response(BillSerializer(get_bill(request.user, pk)).data)
