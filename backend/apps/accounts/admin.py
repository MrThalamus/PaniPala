from django.contrib import admin

from .models import OtpRequest, User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ("id", "phone", "name", "role", "language", "is_banglalink", "is_active", "otp_verified_at")
    list_filter = ("role", "is_active", "is_banglalink", "language")
    search_fields = ("phone", "name")
    readonly_fields = ("is_banglalink", "is_staff", "last_login", "last_seen_at", "date_joined", "created_at")
    exclude = ("password", "groups", "user_permissions")


@admin.register(OtpRequest)
class OtpRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "phone", "reference_no", "expires_at", "attempts", "verified_at",
                    "applink_subscription_status")
    search_fields = ("phone", "reference_no")
    list_filter = ("applink_subscription_status",)
