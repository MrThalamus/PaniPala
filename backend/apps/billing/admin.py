from django.contrib import admin
from django.forms.models import model_to_dict

from apps.core.audit import audit

from .models import Bill, Payment, SeasonAgreement


class SeasonBillInline(admin.TabularInline):
    model = Bill
    fk_name = "agreement"
    extra = 0
    can_delete = False
    fields = ("code", "installment_no", "installment_count", "area_decimal", "amount_taka", "status", "due_date",
              "issued_at")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(SeasonAgreement)
class SeasonAgreementAdmin(admin.ModelAdmin):
    """Read-mostly (docs/BIGHA_MODE.md 3.3): the locked season values are shown, not edited; staff may change
    the status label. Every admin change is written to the AuditLog."""

    list_display = ("id", "pump", "farmer", "plot", "season_start", "area_decimal", "bigha_rate", "installments",
                    "total_taka", "status")
    list_filter = ("status", "pump")
    search_fields = ("farmer__phone", "farmer__name", "pump__name", "plot__name")
    readonly_fields = ("pump", "farmer", "plot", "season_start", "season_end", "area_decimal",
                       "original_area_decimal", "bigha_rate", "installments", "total_taka", "original_total_taka",
                       "created_by_booking", "created_at")
    inlines = [SeasonBillInline]

    def has_add_permission(self, request):
        return False

    def save_model(self, request, obj, form, change):
        before = model_to_dict(SeasonAgreement.objects.get(pk=obj.pk), fields=["status"]) if change else {}
        super().save_model(request, obj, form, change)
        audit(request.user, "agreement.admin_update", obj, before, model_to_dict(obj, fields=["status"]))


@admin.register(Bill)
class BillAdmin(admin.ModelAdmin):
    list_display = ("code", "kind", "booking", "agreement", "installment_no", "farmer", "pump", "billed_minutes",
                    "rate", "amount_taka", "status", "issued_at", "clock_flag")
    list_filter = ("kind", "status", "clock_flag")
    search_fields = ("code", "booking__code", "farmer__phone", "farmer__name")
    readonly_fields = ("kind", "agreement", "installment_no", "installment_count", "area_decimal", "due_date",
                       "run_seconds", "paused_seconds", "original_minutes", "original_amount_taka", "issued_at")


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("id", "farmer", "pump", "amount_taka", "method", "status", "recorded_by", "created_at")
    list_filter = ("status", "method")
    search_fields = ("farmer__phone", "farmer__name", "bkash_trx_id")
