from django.core.exceptions import ObjectDoesNotExist
from rest_framework import serializers

from apps.accounts.serializers import UserMiniSerializer

from .models import Booking, TurnEvent


class TurnEventSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = TurnEvent
        fields = ["id", "type", "reason", "note", "effective_time", "source", "clock_flag", "actor_name"]
        read_only_fields = fields

    def get_actor_name(self, obj) -> str:
        return obj.actor.name if obj.actor_id and obj.actor else ""


class BookingSerializer(serializers.ModelSerializer):
    pump = serializers.SerializerMethodField()
    farmer = UserMiniSerializer(read_only=True)
    plot = serializers.SerializerMethodField()
    bill_id = serializers.SerializerMethodField()
    agreement_id = serializers.IntegerField(read_only=True)
    season_preview = serializers.SerializerMethodField()

    class Meta:
        model = Booking
        fields = ["id", "code", "pump", "farmer", "plot", "date", "slot_no", "slot_start", "slot_end", "status",
                  "locked_rate", "removal_reason", "source", "is_priority", "started_at", "ended_at", "bill_id",
                  "created_at", "billing_mode", "agreement_id", "run_seconds", "paused_seconds", "season_preview"]
        read_only_fields = fields

    def get_pump(self, obj) -> dict:
        return {"id": obj.pump_id, "name": obj.pump.name}

    def get_plot(self, obj) -> dict:
        return {"id": obj.plot_id, "name": obj.plot.name, "area_decimal": obj.plot.area_decimal}

    def get_season_preview(self, obj) -> dict | None:
        """BIGHA_MODE 5: requested/confirmed bookings at per_bigha pumps. Uses the agreement if one exists for
        the plot this season, otherwise the plot area and the pump's current rate."""
        if obj.status not in ("requested", "confirmed"):
            return None
        pump = obj.pump
        mode = obj.billing_mode if obj.status == "confirmed" else pump.billing_mode
        if mode != "per_bigha":
            return None
        from apps.billing.engine import season_total
        from apps.billing.models import SeasonAgreement

        agreement = obj.agreement or SeasonAgreement.objects.filter(
            pump_id=pump.pk, plot_id=obj.plot_id, season_start=pump.season_start).first()
        if agreement is not None:
            return {"area_decimal": agreement.area_decimal, "bigha_rate": agreement.bigha_rate,
                    "total_taka": agreement.total_taka, "installments": agreement.installments,
                    "has_agreement": True}
        area, rate = obj.plot.area_decimal, pump.bigha_rate
        total = season_total(area, rate) if area and rate else None
        return {"area_decimal": area, "bigha_rate": rate, "total_taka": total, "installments": pump.installments,
                "has_agreement": False}

    def get_bill_id(self, obj) -> int | None:
        try:
            return obj.bill.pk
        except ObjectDoesNotExist:
            return None


class BookingDetailSerializer(BookingSerializer):
    events = serializers.SerializerMethodField()

    class Meta(BookingSerializer.Meta):
        fields = BookingSerializer.Meta.fields + ["events"]
        read_only_fields = fields

    def get_events(self, obj) -> list:
        return TurnEventSerializer(obj.events.select_related("actor").order_by("effective_time", "id"), many=True).data


class TurnEventInputSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=["start", "pause", "resume", "stop"])
    reason = serializers.CharField(required=False, allow_blank=True, max_length=20)
    note = serializers.CharField(required=False, allow_blank=True, max_length=200)
    device_time = serializers.DateTimeField(required=False, allow_null=True)
    client_uuid = serializers.UUIDField(required=False, allow_null=True)


class BookingCreateSerializer(serializers.Serializer):
    pump_id = serializers.IntegerField()
    plot_id = serializers.IntegerField()
    date = serializers.DateField()
    slot_no = serializers.IntegerField(min_value=1)
