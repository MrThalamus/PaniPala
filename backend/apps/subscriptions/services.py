"""Subscription services. Phase 2: `apply_notify` stub (full logic, plan_status notification in Phase 10)."""

from django.contrib.auth import get_user_model
from django.db import transaction

from apps.applink.base import mask, normalize_subscription_status
from apps.core import timeutil
from apps.core.audit import audit

from .models import Subscription


def apply_notify(phone: str, status: str, payload: dict) -> Subscription | None:
    """Apply an Applink subscription notification. Returns None if `phone` is not an owner."""
    owner = get_user_model().objects.filter(phone=phone, role="owner").first()
    if owner is None:
        return None
    with transaction.atomic():
        sub, _ = Subscription.objects.select_for_update().get_or_create(owner=owner)
        before = {"status": sub.status}
        sub.status = normalize_subscription_status(status)
        sub.frequency = str(payload.get("frequency") or "")[:20]
        sub.last_notified_at = timeutil.now()
        sub.last_payload = mask(payload)
        sub.save()
        audit(None, "subscription.notify", sub, before, {"status": sub.status}, source="system")
    return sub
