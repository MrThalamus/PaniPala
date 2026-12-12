from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.core.permissions import IsFarmerOrOwner

from .models import Notification
from .serializers import NotificationSerializer
from .services import mark_all_read

LATEST = 50


@api_view(["GET"])
@permission_classes([IsFarmerOrOwner])
def notifications(request):
    qs = Notification.objects.filter(user=request.user).order_by("-created_at", "-id")[:LATEST]
    return Response({"results": NotificationSerializer(qs, many=True).data})


@api_view(["POST"])
@permission_classes([IsFarmerOrOwner])
def read_all(request):
    mark_all_read(request.user)
    return Response({"ok": True})
