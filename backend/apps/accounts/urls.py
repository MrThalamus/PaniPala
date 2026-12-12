from django.urls import path

from . import views

urlpatterns = [
    path("auth/otp/request/", views.otp_request, name="otp-request"),
    path("auth/otp/verify/", views.otp_verify, name="otp-verify"),
    path("auth/register/", views.register, name="register"),
    path("auth/refresh/", views.refresh, name="token-refresh"),
    path("auth/admin-login/", views.admin_login, name="admin-login"),
    path("me/", views.me, name="me"),
]
