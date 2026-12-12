from django.contrib import admin

from .models import Bill, Payment


@admin.register(Bill)
class BillAdmin(admin.ModelAdmin):
    list_display = ("code", "booking", "farmer", "pump", "billed_minutes", "rate", "amount_taka", "status",
                    "issued_at", "clock_flag")
    list_filter = ("status", "clock_flag")
    search_fields = ("code", "booking__code", "farmer__phone", "farmer__name")
    readonly_fields = ("run_seconds", "paused_seconds", "original_minutes", "original_amount_taka", "issued_at")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("id", "farmer", "pump", "amount_taka", "method", "status", "recorded_by", "created_at")
    list_filter = ("status", "method")
    search_fields = ("farmer__phone", "farmer__name", "bkash_trx_id")
