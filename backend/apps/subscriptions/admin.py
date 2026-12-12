from django.contrib import admin

from .models import Subscription


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ("owner", "status", "frequency", "last_charged_date", "last_charged_amount", "last_notified_at")
    list_filter = ("status",)
    search_fields = ("owner__phone", "owner__name")
