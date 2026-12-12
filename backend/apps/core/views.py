from django.conf import settings
from django.utils import timezone
from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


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
