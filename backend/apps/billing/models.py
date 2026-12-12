from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Bill(models.Model):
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
    booking = models.OneToOneField("bookings.Booking", on_delete=models.PROTECT, related_name="bill")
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

    def __str__(self):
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
