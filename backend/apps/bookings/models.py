from django.conf import settings
from django.db import models
from django.db.models import Q

from apps.core.models import AppendOnlyMixin


class Booking(models.Model):
    class Status(models.TextChoices):
        REQUESTED = "requested", "Requested"
        CONFIRMED = "confirmed", "Confirmed"
        RUNNING = "running", "Running"
        PAUSED = "paused", "Paused"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"
        REMOVED = "removed", "Removed"
        NO_SHOW = "no_show", "No-show"

    class Source(models.TextChoices):
        APP = "app", "App"
        SMS = "sms", "SMS"

    # Statuses that hold a slot.
    ACTIVE_STATUSES = ("requested", "confirmed", "running", "paused", "completed")
    TERMINAL_STATUSES = ("completed", "cancelled", "removed", "no_show")

    code = models.CharField(max_length=4, unique=True)
    pump = models.ForeignKey("pumps.Pump", on_delete=models.PROTECT, related_name="bookings")
    farmer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="bookings")
    plot = models.ForeignKey("pumps.Plot", on_delete=models.PROTECT, related_name="bookings")
    date = models.DateField()
    slot_no = models.PositiveSmallIntegerField()
    slot_start = models.DateTimeField()
    slot_end = models.DateTimeField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.REQUESTED)
    locked_rate = models.PositiveIntegerField(null=True, blank=True)
    # R13: the pump's billing mode copied at confirm (like the R3 rate lock).
    billing_mode = models.CharField(max_length=10, default="hourly",
                                    choices=[("hourly", "Per hour"), ("per_bigha", "Per bigha (season)")])
    agreement = models.ForeignKey("billing.SeasonAgreement", null=True, blank=True, on_delete=models.PROTECT,
                                  related_name="bookings")
    # Run record, both modes: set on stop by the billing engine.
    run_seconds = models.PositiveIntegerField(null=True, blank=True)
    paused_seconds = models.PositiveIntegerField(null=True, blank=True)
    removal_reason = models.CharField(max_length=200, blank=True)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.APP)
    is_priority = models.BooleanField(default=False)
    priority_used_by = models.OneToOneField(
        "self", null=True, blank=True, on_delete=models.SET_NULL, related_name="priority_source"
    )
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    next_alert_sent_at = models.DateTimeField(null=True, blank=True)
    shift_alert_start = models.DateTimeField(null=True, blank=True)
    overrun_alert_sent_at = models.DateTimeField(null=True, blank=True)
    auto_stopped = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["date", "slot_no", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["pump", "date", "slot_no"],
                condition=Q(status__in=["requested", "confirmed", "running", "paused", "completed"]),
                name="uniq_active_slot",
            )
        ]
        indexes = [models.Index(fields=["pump", "date", "status"])]

    def __str__(self):
        return f"{self.code} {self.date} slot {self.slot_no} ({self.status})"


class TurnEvent(AppendOnlyMixin, models.Model):
    class Type(models.TextChoices):
        START = "start", "Start"
        PAUSE = "pause", "Pause"
        RESUME = "resume", "Resume"
        STOP = "stop", "Stop"

    class Reason(models.TextChoices):
        POWER_CUT = "power_cut", "Power cut"
        PUMP_FAULT = "pump_fault", "Pump fault"
        FARMER_REQUEST = "farmer_request", "Farmer request"
        OTHER = "other", "Other"
        AUTO_PAUSE_LIMIT = "auto_pause_limit", "Auto stop: pause over 60 min"

    class Source(models.TextChoices):
        APP = "app", "App"
        SMS = "sms", "SMS"
        OFFLINE_SYNC = "offline_sync", "Offline sync"
        SYSTEM = "system", "System"

    PAUSE_REASONS = ("power_cut", "pump_fault", "farmer_request", "other")

    booking = models.ForeignKey(Booking, on_delete=models.PROTECT, related_name="events")
    type = models.CharField(max_length=10, choices=Type.choices)
    reason = models.CharField(max_length=20, choices=Reason.choices, blank=True)
    note = models.CharField(max_length=200, blank=True)
    device_time = models.DateTimeField(null=True, blank=True)
    server_time = models.DateTimeField(auto_now_add=True)
    effective_time = models.DateTimeField()
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="turn_events"
    )
    source = models.CharField(max_length=15, choices=Source.choices, default=Source.APP)
    client_uuid = models.UUIDField(null=True, blank=True, unique=True)
    clock_flag = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["effective_time", "id"]

    def __str__(self):
        return f"{self.booking.code} {self.type} @ {self.effective_time:%H:%M:%S}"
