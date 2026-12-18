from django.contrib import admin

from apps.core.admin import ReadOnlyAdmin

from .models import Booking, TurnEvent


class TurnEventInline(admin.TabularInline):
    model = TurnEvent
    extra = 0
    can_delete = False
    fields = ("type", "reason", "effective_time", "device_time", "server_time", "actor", "source", "clock_flag")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("code", "pump", "farmer", "date", "slot_no", "status", "billing_mode", "locked_rate",
                    "run_seconds", "source", "is_priority")
    list_filter = ("status", "billing_mode", "source", "is_priority", "date")
    search_fields = ("code", "farmer__phone", "farmer__name", "pump__name")
    # Status changes go through bookings.state.transition only.
    readonly_fields = ("status", "locked_rate", "billing_mode", "agreement", "run_seconds", "paused_seconds",
                       "started_at", "ended_at", "auto_stopped", "created_at", "updated_at")
    inlines = [TurnEventInline]


@admin.register(TurnEvent)
class TurnEventAdmin(ReadOnlyAdmin):
    list_display = ("id", "booking", "type", "reason", "effective_time", "actor", "source", "clock_flag")
    list_filter = ("type", "reason", "source", "clock_flag")
    search_fields = ("booking__code",)
