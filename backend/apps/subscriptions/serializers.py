from django.conf import settings
from rest_framework import serializers

from .models import Subscription


class SubscriptionSerializer(serializers.ModelSerializer):
    price_taka = serializers.SerializerMethodField()

    class Meta:
        model = Subscription
        fields = ["status", "frequency", "last_charged_date", "last_charged_amount", "last_notified_at", "price_taka"]
        read_only_fields = fields

    def get_price_taka(self, obj) -> int:
        return settings.OWNER_PLAN_PRICE_TAKA
