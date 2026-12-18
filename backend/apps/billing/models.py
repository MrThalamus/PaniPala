from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q


class SeasonAgreement(models.Model):
    """R14 (docs/BIGHA_MODE.md): one per (pump, plot, season) at a per_bigha pump. Area and rate are locked
    when the owner confirms the first booking; the season charge is billed as 1-3 installment Bills."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        CLOSED = "closed", "Closed"

    pump = models.ForeignKey("pumps.Pump", on_delete=models.PROTECT, related_name="agreements")
    farmer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="agreements")
    plot = models.ForeignKey("pumps.Plot", on_delete=models.PROTECT, related_name="agreements")
    season_start = models.DateField()
    season_end = models.DateField()
    area_decimal = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    original_area_decimal = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    bigha_rate = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    installments = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(3)])
    total_taka = models.PositiveIntegerField()
    original_total_taka = models.PositiveIntegerField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    created_by_booking = models.ForeignKey("bookings.Booking", null=True, blank=True, on_delete=models.SET_NULL,
                                           related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-season_start", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["pump", "plot", "season_start"], name="uniq_agreement_per_plot_season"),
        ]

    def __str__(self):
        return f"Agreement {self.pk}: {self.area_decimal} dec x {self.bigha_rate} Tk/bigha = {self.total_taka} Tk"


class Bill(models.Model):
    class Kind(models.TextChoices):
        TURN = "turn", "Turn"
        SEASON = "season", "Season installment"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        AUTO_ACCEPTED = "auto_accepted", "Auto-accepted"
        DISPUTED = "disputed", "Disputed"
        ADJUSTED = "adjusted", "Adjusted"
        KEPT = "kept", "Kept"

    AGREED_STATUSES = ("accepted", "auto_accepted", "adjusted")
    PENDING_STATUSES = ("pending",)
    IN_DISPUTE_STATUSES = ("disputed", "kept")

    code = models.CharField(max_length=4, unique=True)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.TURN)
    booking = models.OneToOneField("bookings.Booking", null=True, blank=True, on_delete=models.PROTECT,
                                   related_name="bill")  # null for season bills
    agreement = models.ForeignKey(SeasonAgreement, null=True, blank=True, on_delete=models.PROTECT,
                                  related_name="bills")
    installment_no = models.PositiveSmallIntegerField(null=True, blank=True)
    installment_count = models.PositiveSmallIntegerField(null=True, blank=True)
    area_decimal = models.PositiveIntegerField(null=True, blank=True)  # area used for this season bill
    claimed_area_decimal = models.PositiveIntegerField(null=True, blank=True)  # R17
    due_date = models.DateField(null=True, blank=True)
    pump = models.ForeignKey("pumps.Pump", on_delete=models.PROTECT, related_name="bills")
    farmer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="bills")
    run_seconds = models.PositiveIntegerField()
    paused_seconds = models.PositiveIntegerField()
    billed_minutes = models.PositiveIntegerField()
    original_minutes = models.PositiveIntegerField()
    rate = models.PositiveIntegerField()
    amount_taka = models.PositiveIntegerField()
    original_amount_taka = models.PositiveIntegerField()
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.PENDING)
    claimed_minutes = models.PositiveIntegerField(null=True, blank=True)
    dispute_reason = models.CharField(max_length=200, blank=True)
    owner_note = models.CharField(max_length=200, blank=True)
    issued_at = models.DateTimeField()
    responded_at = models.DateTimeField(null=True, blank=True)
    reminder_sent_at = models.DateTimeField(null=True, blank=True)
    clock_flag = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-issued_at", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["agreement", "installment_no"], condition=Q(kind="season"),
                                    name="uniq_season_installment"),
            models.CheckConstraint(
                condition=(Q(kind="turn", booking__isnull=False)
                           | Q(kind="season", agreement__isnull=False, installment_no__isnull=False)),
                name="bill_kind_links"),
        ]

    def __str__(self):
        if self.kind == self.Kind.SEASON:
            return f"Bill {self.code}: season {self.installment_no}/{self.installment_count} = {self.amount_taka} Tk ({self.status})"
        return f"Bill {self.code}: {self.billed_minutes} min = {self.amount_taka} Tk ({self.status})"


class Payment(models.Model):
    class Method(models.TextChoices):
        CASH = "cash", "Cash"
        BKASH = "bkash", "bKash"

    class Status(models.TextChoices):
        CONFIRMED = "confirmed", "Confirmed"
        FARMER_CLAIMED = "farmer_claimed", "Claimed by farmer"
        REJECTED = "rejected", "Rejected"

    pump = models.ForeignKey("pumps.Pump", on_delete=models.PROTECT, related_name="payments")
    farmer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="payments")
    amount_taka = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    method = models.CharField(max_length=10, choices=Method.choices)
    bkash_trx_id = models.CharField(max_length=30, blank=True)
    status = models.CharField(max_length=15, choices=Status.choices)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="recorded_payments"
    )
    note = models.CharField(max_length=200, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    client_uuid = models.UUIDField(null=True, blank=True, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"Payment {self.amount_taka} Tk {self.method} ({self.status})"
