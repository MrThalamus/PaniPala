"""Owner Plan (৳50/month) through Applink Subscription (MASTER_PROMPT 6.6, 8.4, Phase 10).

Status values: UNREGISTERED, PENDING, REGISTERED. Applink confirms a subscription by calling our
notify webhook (`apply_notify`); in mock mode the mock adapter calls it immediately when
MOCK_SUBSCRIPTION_AUTO_CONFIRM=1.
"""

from django.contrib.auth import get_user_model
from django.db import transaction

from apps.applink.base import ApplinkError, ApplinkUnavailable, mask, normalize_subscription_status
from apps.applink.client import get_client
from apps.core import timeutil
from apps.core.audit import audit
from apps.core.exceptions import DomainError

from .models import Subscription

S = Subscription.Status


def _notify_plan(sub: Subscription) -> None:
    from apps.notifications.services import notify

    notify(sub.owner, "plan_status", {"status": sub.status}, sms=False)


def _unavailable(exc) -> DomainError:
    if isinstance(exc, ApplinkError) and exc.code != "E1603":
        return DomainError("subscription_failed", f"Applink refused the request ({exc.code}).", status=400)
    return DomainError("applink_unavailable", "The Applink service is not reachable. Please try again.", status=503)


def get_subscription(owner) -> Subscription:
    sub, _ = Subscription.objects.get_or_create(owner=owner)
    return sub


def _set_status(sub: Subscription, status: str, action: str, actor, source: str, **extra) -> Subscription:
    """Save a new status with audit; notify the owner when the status changed."""
    with transaction.atomic():
        sub = Subscription.objects.select_for_update().select_related("owner").get(pk=sub.pk)
        before = {"status": sub.status}
        sub.status = status
        for key, value in extra.items():
            setattr(sub, key, value)
        sub.save()
        audit(actor, action, sub, before, {"status": sub.status, **{k: str(v) for k, v in extra.items()}},
              source=source)
    if before["status"] != sub.status:
        _notify_plan(sub)
    return sub


def subscribe(owner) -> Subscription:
    """Ask Applink to subscribe the owner. Returns PENDING until Applink confirms (or REGISTERED at once)."""
    sub = get_subscription(owner)
    if sub.status == S.REGISTERED:
        return sub
    try:
        res = get_client().subscription_send(owner.phone, True)
    except (ApplinkError, ApplinkUnavailable) as exc:
        raise _unavailable(exc) from None
    sub.refresh_from_db()
    if sub.status == S.REGISTERED:  # the notify callback already arrived (mock auto-confirm)
        audit(owner, "subscription.subscribe", sub, {}, {"status": sub.status})
        return sub
    return _set_status(sub, normalize_subscription_status(res["subscription_status"]), "subscription.subscribe",
                       owner, "app")


def unsubscribe(owner) -> Subscription:
    """Ask Applink to stop the Owner Plan. Running turns can still be paused/resumed/stopped (6.6)."""
    sub = get_subscription(owner)
    if sub.status == S.UNREGISTERED:
        return sub
    try:
        get_client().subscription_send(owner.phone, False)
    except (ApplinkError, ApplinkUnavailable) as exc:
        raise _unavailable(exc) from None
    sub.refresh_from_db()
    if sub.status == S.UNREGISTERED:  # notify callback already applied
        audit(owner, "subscription.unsubscribe", sub, {}, {"status": sub.status})
        return sub
    return _set_status(sub, S.UNREGISTERED, "subscription.unsubscribe", owner, "app")


def refresh(owner) -> Subscription:
    """Read status and last charge from Applink getSubscriberChargingInfo."""
    sub = get_subscription(owner)
    try:
        rows = get_client().subscription_charging_info([owner.phone])
    except (ApplinkError, ApplinkUnavailable) as exc:
        raise _unavailable(exc) from None
    row = next((r for r in rows if r.get("phone") == owner.phone), None)
    if row is None:
        return sub
    return _set_status(sub, normalize_subscription_status(row.get("subscription_status")), "subscription.refresh",
                       owner, "app", last_charged_date=str(row.get("last_charged_date") or "")[:30],
                       last_charged_amount=str(row.get("last_charged_amount") or "")[:20])


def apply_notify(phone: str, status: str, payload: dict) -> Subscription | None:
    """8.4: Applink subscription notification. Returns None if `phone` is not a pump owner (caller logs it)."""
    owner = get_user_model().objects.filter(phone=phone, role="owner").first()
    if owner is None:
        return None
    sub = get_subscription(owner)
    return _set_status(sub, normalize_subscription_status(status), "subscription.notify", None, "system",
                       frequency=str(payload.get("frequency") or "")[:20], last_notified_at=timeutil.now(),
                       last_payload=mask(payload))


def base_size() -> int | None:
    """Applink subscriber count for the admin stats (None if Applink is unreachable)."""
    try:
        return get_client().subscription_base_size()
    except (ApplinkError, ApplinkUnavailable):
        return None
