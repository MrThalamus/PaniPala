from django.contrib import admin

from .models import Plot, Pump


@admin.register(Pump)
class PumpAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "owner", "village", "upazila", "billing_mode", "hourly_rate", "bigha_rate",
                    "installments", "slot_minutes", "open_time", "close_time", "is_active")
    list_filter = ("is_active", "billing_mode", "power_source", "slot_minutes", "district")
    search_fields = ("name", "village", "upazila", "owner__phone", "owner__name")


@admin.register(Plot)
class PlotAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "farmer", "pump", "area_decimal", "is_default")
    list_filter = ("is_default",)
    search_fields = ("name", "farmer__phone", "farmer__name")
