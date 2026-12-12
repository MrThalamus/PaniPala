from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from apps.core.permissions import IsOwner

from . import services
from .serializers import SubscriptionSerializer


def _ok(sub) -> Response:
    return Response(SubscriptionSerializer(sub).data)


@api_view(["GET"])
@permission_classes([IsOwner])
def subscription(request):
    return _ok(services.get_subscription(request.user))


@api_view(["POST"])
@permission_classes([IsOwner])
def subscribe(request):
    return _ok(services.subscribe(request.user))


@api_view(["POST"])
@permission_classes([IsOwner])
def unsubscribe(request):
    return _ok(services.unsubscribe(request.user))


@api_view(["POST"])
@permission_classes([IsOwner])
def refresh(request):
    return _ok(services.refresh(request.user))
