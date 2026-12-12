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

    class Meta:
        model = Booking
        fields = ["id", "code", "pump", "farmer", "plot", "date", "slot_no", "slot_start", "slot_end", "status",
                  "locked_rate", "removal_reason", "source", "is_priority", "started_at", "ended_at", "bill_id",
                  "created_at"]
        read_only_fields = fields

    def get_pump(self, obj) -> dict:
        return {"id": obj.pump_id, "name": obj.pump.name}

    def get_plot(self, obj) -> dict:
        return {"id": obj.plot_id, "name": obj.plot.name, "area_decimal": obj.plot.area_decimal}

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
