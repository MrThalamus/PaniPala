from django.conf import settings
from django.db import models


class Mode(models.TextChoices):
    MOCK = "mock", "Mock"
    LIVE = "live", "Live"


class SmsMessage(models.Model):
    class Direction(models.TextChoices):
        IN = "in", "Incoming"
        OUT = "out", "Outgoing"

    class Status(models.TextChoices):
        QUEUED = "queued", "Queued"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"
        RECEIVED = "received", "Received"

    class DeliveryStatus(models.TextChoices):
        DELIVERED = "DELIVERED", "Delivered"
        EXPIRED = "EXPIRED", "Expired"
        DELETED = "DELETED", "Deleted"
        UNDELIVERABLE = "UNDELIVERABLE", "Undeliverable"
        ACCEPTED = "ACCEPTED", "Accepted"
        UNKNOWN = "UNKNOWN", "Unknown"
        REJECTED = "REJECTED", "Rejected"

    direction = models.CharField(max_length=3, choices=Direction.choices)
    phone = models.CharField(max_length=20, db_index=True)
    body = models.TextField()
    status = models.CharField(max_length=10, choices=Status.choices)
    delivery_status = models.CharField(max_length=15, choices=DeliveryStatus.choices, blank=True)
    applink_request_id = models.CharField(max_length=64, blank=True)
    applink_message_id = models.CharField(max_length=64, blank=True, db_index=True)
    error = models.CharField(max_length=255, blank=True)
    retries = models.PositiveSmallIntegerField(default=0)
    mode = models.CharField(max_length=4, choices=Mode.choices)
    kind = models.CharField(max_length=40, blank=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="sms_messages"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.direction} {self.phone}: {self.body[:40]}"


class ApplinkCallLog(models.Model):
    """Every Applink call (outbound) and webhook (inbound). Passwords are stored as '***'."""

    class Direction(models.TextChoices):
        OUTBOUND = "outbound", "Outbound"
        INBOUND = "inbound", "Inbound"

    endpoint = models.CharField(max_length=100)
    mode = models.CharField(max_length=4, choices=Mode.choices)
    request_json = models.JSONField(default=dict, blank=True)
    response_json = models.JSONField(null=True, blank=True)
    http_status = models.PositiveSmallIntegerField(null=True, blank=True)
    status_code = models.CharField(max_length=10, blank=True)
    duration_ms = models.PositiveIntegerField(default=0)
    error = models.CharField(max_length=255, blank=True)
    direction = models.CharField(max_length=8, choices=Direction.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.direction} {self.endpoint} {self.status_code or self.http_status or ''}"
