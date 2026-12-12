from rest_framework import serializers

from apps.accounts.serializers import UserMiniSerializer
from apps.bookings.serializers import TurnEventSerializer

from .models import Bill, Payment
from .services import AUTO_ACCEPT_AFTER


class BillSerializer(serializers.ModelSerializer):
    booking_id = serializers.IntegerField(read_only=True)
    booking_code = serializers.CharField(source="booking.code", read_only=True)
    pump = serializers.SerializerMethodField()
    farmer = UserMiniSerializer(read_only=True)
    date = serializers.DateField(source="booking.date", read_only=True)
    slot_no = serializers.IntegerField(source="booking.slot_no", read_only=True)
    is_paid = serializers.SerializerMethodField()
    auto_accept_at = serializers.SerializerMethodField()
    events = serializers.SerializerMethodField()

    class Meta:
        model = Bill
        fields = ["id", "code", "booking_id", "booking_code", "pump", "farmer", "date", "slot_no", "run_seconds",
                  "paused_seconds", "billed_minutes", "original_minutes", "rate", "amount_taka",
                  "original_amount_taka", "status", "claimed_minutes", "dispute_reason", "owner_note", "issued_at",
                  "responded_at", "clock_flag", "is_paid", "auto_accept_at", "events"]
        read_only_fields = fields

    def get_pump(self, obj) -> dict:
        return {"id": obj.pump_id, "name": obj.pump.name}

    def get_is_paid(self, obj) -> bool:
        """FIFO allocation of confirmed payments (billing/ledger.py). Views pass `paid_bill_ids`."""
        paid = self.context.get("paid_bill_ids")
        if paid is None:
            from .ledger import paid_bill_ids

            paid = paid_bill_ids([obj])
        return obj.pk in paid

    def get_auto_accept_at(self, obj):
        if obj.status != Bill.Status.PENDING:
            return None
        return serializers.DateTimeField().to_representation(obj.issued_at + AUTO_ACCEPT_AFTER)

    def get_events(self, obj) -> list:
        events = obj.booking.events.select_related("actor").order_by("effective_time", "id")
        return TurnEventSerializer(events, many=True).data


class PaymentSerializer(serializers.ModelSerializer):
    pump = serializers.SerializerMethodField()
    farmer = UserMiniSerializer(read_only=True)
    recorded_by_name = serializers.CharField(source="recorded_by.name", read_only=True)

    class Meta:
        model = Payment
        fields = ["id", "pump", "farmer", "amount_taka", "method", "bkash_trx_id", "status", "note",
                  "recorded_by_name", "created_at", "confirmed_at"]
        read_only_fields = fields

    def get_pump(self, obj) -> dict:
        return {"id": obj.pump_id, "name": obj.pump.name}


class PaymentInputSerializer(serializers.Serializer):
    pump_id = serializers.IntegerField()
    farmer_id = serializers.IntegerField(required=False)
    amount_taka = serializers.IntegerField(min_value=1, max_value=10_000_000)
    method = serializers.ChoiceField(choices=["cash", "bkash"])
    bkash_trx_id = serializers.CharField(required=False, allow_blank=True, max_length=30)
    note = serializers.CharField(required=False, allow_blank=True, max_length=200)
    client_uuid = serializers.UUIDField(required=False, allow_null=True)


class DisputeSerializer(serializers.Serializer):
    claimed_minutes = serializers.IntegerField()
    reason = serializers.CharField(allow_blank=True, max_length=200)


class ResolveSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["adjust", "keep"])
    note = serializers.CharField(required=False, allow_blank=True, max_length=200)
