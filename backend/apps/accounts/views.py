from rest_framework.decorators import api_view, authentication_classes, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings as jwt_settings
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.exceptions import DomainError
from apps.core.throttles import client_ip

from . import services
from .models import User
from .serializers import UserSerializer


def public(methods):
    def decorator(fn):
        return api_view(methods)(authentication_classes([])(permission_classes([AllowAny])(fn)))

    return decorator


def _auth_response(user, tokens) -> dict:
    return {**tokens, "user": UserSerializer(user).data}


@public(["POST"])
def otp_request(request):
    return Response(services.request_otp(request.data.get("phone"), client_ip(request)))


@public(["POST"])
def otp_verify(request):
    result = services.verify_otp(request.data.get("request_id"), request.data.get("code"))
    if result["is_new"]:
        return Response(result)
    user = result.pop("user")
    return Response({**result, "user": UserSerializer(user).data})


@public(["POST"])
def register(request):
    d = request.data
    user, tokens = services.register(d.get("signup_token"), d.get("role"), d.get("name"), d.get("language"))
    return Response(_auth_response(user, tokens), status=201)


@public(["POST"])
def refresh(request):
    """simplejwt refresh (rotating) + refuse inactive or deleted users."""
    raw = request.data.get("refresh")
    if not isinstance(raw, str) or not raw:
        raise DomainError("token_not_valid", "Session expired. Please log in again.", status=401)
    try:
        token = RefreshToken(raw)  # checks signature, type and expiry
        user = User.objects.filter(pk=token.payload.get(jwt_settings.USER_ID_CLAIM)).first()
        if user is None or not user.is_active:
            raise DomainError("token_not_valid", "Session expired. Please log in again.", status=401)
        serializer = TokenRefreshSerializer(data={"refresh": raw})
        serializer.is_valid(raise_exception=True)
    except TokenError:
        raise DomainError("token_not_valid", "Session expired. Please log in again.", status=401) from None
    data = serializer.validated_data
    return Response({"access": data["access"], "refresh": data.get("refresh", raw)})


@public(["POST"])
def admin_login(request):
    user, tokens = services.admin_login(request.data.get("phone"), request.data.get("password"), request)
    return Response(_auth_response(user, tokens))


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
def me(request):
    if request.method == "PATCH":
        services.update_me(request.user, request.data)
    return Response(UserSerializer(request.user).data)
