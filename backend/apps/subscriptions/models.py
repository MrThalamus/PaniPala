from django.conf import settings
from django.db import models


class Subscription(models.Model):
    """Owner Plan (৳50/month) state, mirrored from Applink Subscription."""

    class Status(models.TextChoices):
        UNREGISTERED = "UNREGISTERED", "Unregistered"
        PENDING = "PENDING", "Pending"
        REGISTERED = "REGISTERED", "Registered"

    owner = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="subscription")
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.UNREGISTERED)
    frequency = models.CharField(max_length=20, blank=True)
    last_charged_date = models.CharField(max_length=30, blank=True)
    last_charged_amount = models.CharField(max_length=20, blank=True)
    last_notified_at = models.DateTimeField(null=True, blank=True)
    last_payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.owner_id}: {self.status}"


def owner_plan_active(owner) -> bool:
    """MASTER_PROMPT 6.6: (not SUBSCRIPTION_REQUIRED) or subscription REGISTERED."""
    if not settings.SUBSCRIPTION_REQUIRED:
        return True
    return Subscription.objects.filter(owner_id=owner.pk, status=Subscription.Status.REGISTERED).exists()
