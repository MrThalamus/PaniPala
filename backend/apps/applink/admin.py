from django.contrib import admin

from apps.core.admin import ReadOnlyAdmin

from .models import ApplinkCallLog, SmsMessage


@admin.register(SmsMessage)
class SmsMessageAdmin(admin.ModelAdmin):
    list_display = ("id", "created_at", "direction", "phone", "kind", "status", "delivery_status", "mode", "retries")
    list_filter = ("direction", "status", "delivery_status", "mode", "kind")
    search_fields = ("phone", "body", "applink_message_id")


@admin.register(ApplinkCallLog)
class ApplinkCallLogAdmin(ReadOnlyAdmin):
    list_display = ("id", "created_at", "direction", "endpoint", "mode", "http_status", "status_code", "duration_ms")
    list_filter = ("direction", "mode", "endpoint", "status_code")
