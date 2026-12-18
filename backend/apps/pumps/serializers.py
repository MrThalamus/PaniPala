from django.conf import settings
from rest_framework import serializers
from rest_framework.exceptions import ErrorDetail

from apps.accounts.serializers import UserMiniSerializer

from .models import Plot, Pump

TIME_INPUT = ["%H:%M", "%H:%M:%S"]


def _minutes(t) -> int:
    return t.hour * 60 + t.minute


def _code(code: str) -> ErrorDetail:
    return ErrorDetail(code, code=code)


class PumpSerializer(serializers.ModelSerializer):
    owner = UserMiniSerializer(read_only=True)
    slot_count = serializers.IntegerField(read_only=True)
    plan_active = serializers.SerializerMethodField()
    billing_mode_locked = serializers.SerializerMethodField()
    open_time = serializers.TimeField(format="%H:%M", input_formats=TIME_INPUT, required=False)
    close_time = serializers.TimeField(format="%H:%M", input_formats=TIME_INPUT, required=False)

    class Meta:
        model = Pump
        fields = ["id", "name", "village", "upazila", "district", "power_source", "hourly_rate", "slot_minutes",
                  "open_time", "close_time", "season_start", "season_end", "is_active", "slot_count", "owner",
                  "plan_active", "billing_mode", "bigha_rate", "installments", "billing_mode_locked"]
        read_only_fields = ["id"]

    def get_plan_active(self, obj) -> bool:
        """6.6. Uses select_related('owner__subscription') when the view provides it."""
        if not settings.SUBSCRIPTION_REQUIRED:
            return True
        sub = getattr(obj.owner, "subscription", None) if hasattr(obj.owner, "subscription") else None
        return bool(sub and sub.status == "REGISTERED")

    def get_billing_mode_locked(self, obj) -> bool:
        from apps.billing.season import billing_mode_locked

        return billing_mode_locked(obj)

    def validate(self, attrs):
        def get(key, default=None):
            if key in attrs:
                return attrs[key]
            return getattr(self.instance, key, default) if self.instance else default

        open_t = get("open_time", Pump._meta.get_field("open_time").default)
        close_t = get("close_time", Pump._meta.get_field("close_time").default)
        slot = get("slot_minutes", Pump._meta.get_field("slot_minutes").default)
        errors = {}
        span = _minutes(close_t) - _minutes(open_t)
        if span <= 0:
            errors["close_time"] = [_code("after_open")]
        elif span < slot:
            errors["close_time"] = [_code("too_short_for_slot")]
        start, end = get("season_start"), get("season_end")
        if start and end and end < start:
            errors["season_end"] = [_code("before_start")]
        if get("billing_mode", Pump.BillingMode.HOURLY) == Pump.BillingMode.PER_BIGHA and not get("bigha_rate"):
            errors["bigha_rate"] = [_code("required")]
        if errors:
            raise serializers.ValidationError(errors)
        return attrs


class PlotSerializer(serializers.ModelSerializer):
    pump_id = serializers.PrimaryKeyRelatedField(
        source="pump", queryset=Pump.objects.filter(is_active=True), allow_null=True, required=False
    )
    pump_name = serializers.SerializerMethodField()
    number = serializers.SerializerMethodField()
    area_decimal = serializers.IntegerField(min_value=1, max_value=100000)

    class Meta:
        model = Plot
        fields = ["id", "name", "area_decimal", "pump_id", "pump_name", "is_default", "number"]
        read_only_fields = ["id"]

    def get_pump_name(self, obj) -> str | None:
        return obj.pump.name if obj.pump_id else None

    def get_number(self, obj) -> int:
        numbers = self.context.get("plot_numbers")
        return numbers[obj.pk] if numbers and obj.pk in numbers else obj.number
