from rest_framework import serializers

from apps.accounts.serializers import UserMiniSerializer
from apps.bookings.serializers import TurnEventSerializer

from django.utils import timezone

from .models import Bill, Payment, SeasonAgreement
from .services import AUTO_ACCEPT_AFTER


class BillSerializer(serializers.ModelSerializer):
    booking_id = serializers.IntegerField(read_only=True)
    booking_code = serializers.SerializerMethodField()
    pump = serializers.SerializerMethodField()
    farmer = UserMiniSerializer(read_only=True)
    date = serializers.SerializerMethodField()
    slot_no = serializers.SerializerMethodField()
    is_paid = serializers.SerializerMethodField()
    auto_accept_at = serializers.SerializerMethodField()
    events = serializers.SerializerMethodField()
    agreement_id = serializers.IntegerField(read_only=True)
    season_total_taka = serializers.SerializerMethodField()

    class Meta:
        model = Bill
        fields = ["id", "code", "booking_id", "booking_code", "pump", "farmer", "date", "slot_no", "run_seconds",
                  "paused_seconds", "billed_minutes", "original_minutes", "rate", "amount_taka",
                  "original_amount_taka", "status", "claimed_minutes", "dispute_reason", "owner_note", "issued_at",
                  "responded_at", "clock_flag", "is_paid", "auto_accept_at", "events",
                  "kind", "agreement_id", "installment_no", "installment_count", "area_decimal",
                  "claimed_area_decimal", "due_date", "season_total_taka"]
        read_only_fields = fields

    def get_pump(self, obj) -> dict:
        return {"id": obj.pump_id, "name": obj.pump.name}

    def get_booking_code(self, obj) -> str | None:
        return obj.booking.code if obj.booking_id else None

    def get_date(self, obj) -> str:
        """The turn's date; a season bill's issue date."""
        d = obj.booking.date if obj.booking_id else timezone.localtime(obj.issued_at).date()
        return d.isoformat()

    def get_slot_no(self, obj) -> int | None:
        return obj.booking.slot_no if obj.booking_id else None

    def get_season_total_taka(self, obj) -> int | None:
        return obj.agreement.total_taka if obj.agreement_id else None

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
        if not obj.booking_id:
            return []
        events = obj.booking.events.select_related("actor").order_by("effective_time", "id")
        return TurnEventSerializer(events, many=True).data


class AgreementSerializer(serializers.ModelSerializer):
    """BIGHA_MODE 5 `Agreement`. Views annotate turns_count / run_seconds_total and pass `paid_bill_ids`."""

    pump = serializers.SerializerMethodField()
    farmer = UserMiniSerializer(read_only=True)
    plot = serializers.SerializerMethodField()
    billed_taka = serializers.SerializerMethodField()
    paid_taka = serializers.SerializerMethodField()
    turns_count = serializers.SerializerMethodField()
    run_seconds_total = serializers.SerializerMethodField()
    hours_per_bigha = serializers.SerializerMethodField()

    class Meta:
        model = SeasonAgreement
        fields = ["id", "pump", "farmer", "plot", "season_start", "season_end", "area_decimal",
                  "original_area_decimal", "bigha_rate", "installments", "total_taka", "original_total_taka",
                  "billed_taka", "paid_taka", "status", "created_at", "turns_count", "run_seconds_total",
                  "hours_per_bigha"]
        read_only_fields = fields

    def get_pump(self, obj) -> dict:
        return {"id": obj.pump_id, "name": obj.pump.name}

    def get_plot(self, obj) -> dict:
        return {"id": obj.plot_id, "name": obj.plot.name}

    def _season_bills(self, obj):
        return [b for b in obj.bills.all() if b.kind == Bill.Kind.SEASON]

    def get_billed_taka(self, obj) -> int:
        return sum(b.amount_taka for b in self._season_bills(obj))

    def get_paid_taka(self, obj) -> int:
        """Season bills of this agreement fully covered by FIFO payment allocation (billing/ledger.py)."""
        paid = self.context.get("paid_bill_ids")
        bills = self._season_bills(obj)
        if paid is None:
            from .ledger import paid_bill_ids

            paid = paid_bill_ids(bills)
        return sum(b.amount_taka for b in bills if b.pk in paid)

    def _turns(self, obj):
        return [b for b in obj.bookings.all() if b.status == "completed"]

    def get_turns_count(self, obj) -> int:
        return len(self._turns(obj))

    def get_run_seconds_total(self, obj) -> int:
        return sum(b.run_seconds or 0 for b in self._turns(obj))

    def get_hours_per_bigha(self, obj) -> float:
        bigha = obj.area_decimal / 33
        return round(self.get_run_seconds_total(obj) / 3600 / bigha, 1) if bigha else 0.0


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


class SeasonDisputeSerializer(serializers.Serializer):
    claimed_area_decimal = serializers.IntegerField()
    reason = serializers.CharField(allow_blank=True, max_length=200)


class ResolveSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["adjust", "keep"])
    note = serializers.CharField(required=False, allow_blank=True, max_length=200)
