"""Periodic jobs (MASTER_PROMPT 6.8). Each job is idempotent, safe to run every minute, and returns the
number of objects it affected. Run with `python manage.py run_jobs [--loop 60]` or POST /api/dev/run-jobs/."""

from collections.abc import Callable
from datetime import timedelta

from . import timeutil

NEXT_TURN_WINDOW = timedelta(minutes=15)
OVERRUN_ALERT_AFTER = timedelta(minutes=30)
SMS_MAX_RETRIES = 3


def send_next_turn_alerts() -> int:
    """1. turn_next SMS for confirmed bookings starting within +-15 min, once."""
    from apps.bookings.models import Booking
    from apps.bookings.services import send_turn_next

    now = timeutil.now()
    qs = (Booking.objects.select_related("farmer", "pump")
          .filter(status="confirmed", date=timeutil.localdate(now), next_alert_sent_at__isnull=True,
                  slot_start__lte=now + NEXT_TURN_WINDOW, slot_start__gt=now - NEXT_TURN_WINDOW))
    count = 0
    for b in qs:
        send_turn_next(b, now)
        count += 1
    return count


def enforce_pause_limit() -> int:
    """2. R5: a turn paused continuously for more than 60 min is stopped by the system."""
    from apps.billing.engine import live_state
    from apps.bookings.live import engine_events
    from apps.bookings.models import Booking
    from apps.bookings.services import auto_stop

    now = timeutil.now()
    count = 0
    for b in Booking.objects.select_related("pump", "farmer").filter(status="paused"):
        if live_state(engine_events(b), now, b.slot_start, b.slot_end)["pause_limit_exceeded"]:
            auto_stop(b)
            count += 1
    return count


def send_overrun_alerts() -> int:
    """3. R6: running turn past expected_end + 30 min -> owner alert, once."""
    from apps.bookings.live import expected_end
    from apps.bookings.models import Booking
    from apps.bookings.services import booking_params
    from apps.notifications.services import notify

    now = timeutil.now()
    count = 0
    for b in (Booking.objects.select_related("pump__owner", "farmer")
              .filter(status="running", overrun_alert_sent_at__isnull=True)):
        end = expected_end(b, now)
        if now > end + OVERRUN_ALERT_AFTER:
            b.overrun_alert_sent_at = now
            b.save(update_fields=["overrun_alert_sent_at", "updated_at"])
            minutes = int((now - end).total_seconds() // 60)
            notify(b.pump.owner, "overrun_alert", {**booking_params(b), "minutes": minutes}, sms=True)
            count += 1
    return count


def bill_reminders() -> int:
    """4. R7: reminder for bills pending for 24 h, once."""
    from apps.billing.models import Bill
    from apps.billing.services import REMINDER_AFTER, send_bill_reminder

    now = timeutil.now()
    count = 0
    for bill in (Bill.objects.select_related("booking", "pump", "farmer")
                 .filter(status="pending", issued_at__lte=now - REMINDER_AFTER, reminder_sent_at__isnull=True)):
        send_bill_reminder(bill, now)
        count += 1
    return count


def auto_accept_bills() -> int:
    """5. R7: bills still pending after 72 h become auto_accepted."""
    from apps.billing.models import Bill
    from apps.billing.services import AUTO_ACCEPT_AFTER, auto_accept_bill

    now = timeutil.now()
    count = 0
    for bill in (Bill.objects.select_related("booking", "pump__owner", "farmer")
                 .filter(status="pending", issued_at__lte=now - AUTO_ACCEPT_AFTER)):
        auto_accept_bill(bill, now)
        count += 1
    return count


def retry_failed_sms() -> int:
    """6. Resend failed outgoing SMS, at most 3 retries each."""
    from apps.applink.models import SmsMessage
    from apps.notifications.services import deliver

    count = 0
    for msg in SmsMessage.objects.filter(direction="out", status="failed", retries__lt=SMS_MAX_RETRIES):
        msg.retries += 1
        deliver(msg)
        count += 1
    return count


def issue_season_installments() -> int:
    """7. BIGHA_MODE R16: installment k >= 2 of each active season agreement once its due date has come."""
    from apps.billing.season import issue_due_installments, season_bill_params
    from apps.notifications.services import notify

    bills = issue_due_installments(timeutil.localdate(timeutil.now()))
    for bill in bills:
        notify(bill.farmer, "bill_issued", season_bill_params(bill), sms=True)
    return len(bills)


def close_finished_agreements() -> int:
    """8. BIGHA_MODE 3.3: label agreements closed the day after season_end (open bills stay open)."""
    from apps.billing.season import close_finished

    return close_finished(timeutil.localdate(timeutil.now()))


JOBS: list[tuple[str, Callable[[], int]]] = [
    ("send_next_turn_alerts", send_next_turn_alerts),
    ("enforce_pause_limit", enforce_pause_limit),
    ("send_overrun_alerts", send_overrun_alerts),
    ("bill_reminders", bill_reminders),
    ("auto_accept_bills", auto_accept_bills),
    ("retry_failed_sms", retry_failed_sms),
    ("issue_season_installments", issue_season_installments),
    ("close_finished_agreements", close_finished_agreements),
]


def run_all() -> dict[str, int]:
    return {name: fn() for name, fn in JOBS}
