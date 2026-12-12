"""State machine tests: every row of MASTER_PROMPT section 5 plus forbidden transitions.

Clock starts 2027-02-05 10:00 Dhaka. Default booking: 2027-02-06 slot 1 (06:00-08:00).
"""

from datetime import date, timedelta

import pytest
from django.db import IntegrityError, transaction

from apps.billing.models import Bill
from apps.bookings.models import Booking, TurnEvent
from apps.bookings.state import transition
from apps.core.exceptions import DomainError
from apps.core.models import AuditLog
from apps.subscriptions.models import Subscription
from conftest import dhaka

pytestmark = pytest.mark.django_db

D = date(2027, 2, 6)


def expect_error(code, fn, *args, **kwargs):
    with pytest.raises(DomainError) as e:
        fn(*args, **kwargs)
    assert e.value.code == code, (e.value.code, e.value.message)
    return e.value


def set_plan(owner, status):
    Subscription.objects.filter(owner=owner).update(status=status)


@pytest.fixture
def requested(clock, farmer, pump, plot, book):
    return book(farmer, pump, plot)


@pytest.fixture
def confirmed(requested, owner):
    return transition(requested, "confirm", owner)


@pytest.fixture
def running(confirmed, owner, clock):
    clock.move_to(dhaka(2027, 2, 6, 6, 2))
    return transition(confirmed, "start", owner)


# --- create -----------------------------------------------------------------------------

def test_create_requested(requested, farmer):
    b = requested
    assert b.status == "requested"
    assert len(b.code) == 4
    assert b.farmer == farmer and b.source == "app" and b.locked_rate is None
    assert b.slot_start.isoformat() == "2027-02-06T06:00:00+06:00"
    assert b.slot_end.isoformat() == "2027-02-06T08:00:00+06:00"
    assert AuditLog.objects.filter(action="booking.create", object_id=str(b.pk), actor=farmer).exists()


def test_create_from_sms(clock, farmer, pump, plot):
    b = transition(None, "create", farmer, source="sms", pump=pump, plot=plot, date=D, slot_no=3)
    assert b.source == "sms"
    assert b.slot_start.isoformat() == "2027-02-06T10:00:00+06:00"


def test_create_slot_taken(requested, make_farmer, make_plot, pump, book):
    other = make_farmer("01412000003", "Salma Begum")
    expect_error("slot_taken", book, other, pump, make_plot(other, pump))


def test_cancelled_booking_frees_slot(requested, farmer, pump, plot, book):
    transition(requested, "cancel", farmer)
    again = book(farmer, pump, plot)
    assert again.status == "requested"


def test_create_plan_inactive(clock, owner, farmer, pump, plot, book, settings):
    settings.SUBSCRIPTION_REQUIRED = True
    set_plan(owner, "UNREGISTERED")
    err = expect_error("plan_inactive", book, farmer, pump, plot)
    assert err.status == 403
    settings.SUBSCRIPTION_REQUIRED = False
    assert book(farmer, pump, plot).status == "requested"


@pytest.mark.parametrize("d,field,code", [
    (date(2027, 2, 20), "date", "out_of_window"),   # today + 15
    (date(2027, 2, 4), "date", "out_of_window"),    # yesterday
])
def test_create_date_window(clock, farmer, pump, plot, book, d, field, code):
    err = expect_error("validation_error", book, farmer, pump, plot, d)
    assert err.fields == {field: [code]}


def test_create_last_day_of_window_ok(clock, farmer, pump, plot, book):
    assert book(farmer, pump, plot, date(2027, 2, 19)).status == "requested"


def test_create_out_of_season(clock, farmer, pump, plot, book):
    pump.season_end = date(2027, 2, 5)
    pump.save()
    err = expect_error("validation_error", book, farmer, pump, plot)
    assert err.fields == {"date": ["out_of_season"]}


@pytest.mark.parametrize("slot_no", [0, 7])
def test_create_invalid_slot(clock, farmer, pump, plot, book, slot_no):
    err = expect_error("validation_error", book, farmer, pump, plot, D, slot_no)
    assert err.fields == {"slot_no": ["invalid"]}


def test_create_past_slot(clock, farmer, pump, plot, book):
    err = expect_error("validation_error", book, farmer, pump, plot, date(2027, 2, 5), 1)  # 06:00 < now 10:00
    assert err.fields == {"slot_no": ["past"]}


def test_create_with_someone_elses_plot(clock, farmer, make_farmer, make_plot, pump, book):
    other = make_farmer("01412000003", "Salma Begum")
    err = expect_error("validation_error", book, farmer, pump, make_plot(other, pump))
    assert err.fields == {"plot": ["not_yours"]}


def test_create_inactive_pump(clock, farmer, pump, plot, book):
    pump.is_active = False
    pump.save()
    expect_error("invalid_transition", book, farmer, pump, plot)


def test_owner_cannot_create(clock, owner, pump, plot, book):
    expect_error("forbidden", book, owner, pump, plot)


def test_unique_active_slot_constraint(requested, farmer, pump, plot):
    with pytest.raises(IntegrityError), transaction.atomic():
        Booking.objects.create(code="ZZZZ", pump=pump, farmer=farmer, plot=plot, date=D, slot_no=1,
                               slot_start=requested.slot_start, slot_end=requested.slot_end, status="confirmed")


def test_unique_constraint_ignores_inactive(requested, farmer, pump, plot):
    Booking.objects.create(code="ZZZZ", pump=pump, farmer=farmer, plot=plot, date=D, slot_no=1,
                           slot_start=requested.slot_start, slot_end=requested.slot_end, status="removed")


# --- confirm --------------------------------------------------------------------------------

def test_confirm_locks_rate(confirmed, pump):
    assert confirmed.status == "confirmed" and confirmed.locked_rate == 100
    pump.hourly_rate = 150
    pump.save()
    confirmed.refresh_from_db()
    assert confirmed.locked_rate == 100  # R3


def test_confirm_by_other_owner_forbidden(requested, make_owner):
    other = make_owner("01912000009", "Other owner")
    err = expect_error("forbidden", transition, requested, "confirm", other)
    assert err.status == 403


def test_confirm_twice_invalid(confirmed, owner):
    err = expect_error("invalid_transition", transition, confirmed, "confirm", owner)
    assert err.status == 409


def test_confirm_plan_inactive(requested, owner, settings):
    settings.SUBSCRIPTION_REQUIRED = True
    set_plan(owner, "PENDING")
    expect_error("plan_inactive", transition, requested, "confirm", owner)


# --- remove / cancel ------------------------------------------------------------------------

@pytest.mark.parametrize("fixture", ["requested", "confirmed"])
def test_remove(request, fixture, owner):
    b = request.getfixturevalue(fixture)
    b = transition(b, "remove", owner, reason="  pump repair ")
    assert b.status == "removed" and b.removal_reason == "pump repair"


def test_remove_requires_reason(requested, owner):
    err = expect_error("validation_error", transition, requested, "remove", owner, reason="  ")
    assert err.fields == {"reason": ["required"]}


def test_farmer_cannot_remove(requested, farmer):
    expect_error("forbidden", transition, requested, "remove", farmer, reason="x")


@pytest.mark.parametrize("fixture", ["requested", "confirmed"])
def test_cancel(request, fixture, farmer):
    b = transition(request.getfixturevalue(fixture), "cancel", farmer)
    assert b.status == "cancelled"


def test_cancel_exactly_two_hours_before_ok(confirmed, farmer, clock):
    clock.move_to(dhaka(2027, 2, 6, 4, 0))
    assert transition(confirmed, "cancel", farmer).status == "cancelled"


def test_cancel_too_late(confirmed, farmer, clock):
    clock.move_to(dhaka(2027, 2, 6, 4, 0, 1))
    expect_error("too_late_to_cancel", transition, confirmed, "cancel", farmer)


def test_other_farmer_cannot_cancel(requested, make_farmer):
    expect_error("forbidden", transition, requested, "cancel", make_farmer("01412000003", "Salma"))


# --- no-show --------------------------------------------------------------------------------

def test_no_show_after_15_min(confirmed, owner, clock):
    clock.move_to(dhaka(2027, 2, 6, 6, 15))
    b = transition(confirmed, "no_show", owner)
    assert b.status == "no_show"
    assert not Bill.objects.exists()


def test_no_show_too_early(confirmed, owner, clock):
    clock.move_to(dhaka(2027, 2, 6, 6, 14, 59))
    expect_error("too_early_for_no_show", transition, confirmed, "no_show", owner)


def test_no_show_on_requested_invalid(requested, owner, clock):
    clock.move_to(dhaka(2027, 2, 6, 7, 0))
    expect_error("invalid_transition", transition, requested, "no_show", owner)


# --- start ------------------------------------------------------------------------------------

def test_start(running):
    assert running.status == "running"
    assert running.started_at == dhaka(2027, 2, 6, 6, 2)
    ev = running.events.get()
    assert ev.type == "start" and ev.source == "app"


def test_start_30_min_early_ok(confirmed, owner, clock):
    clock.move_to(dhaka(2027, 2, 6, 5, 30))
    assert transition(confirmed, "start", owner).status == "running"


def test_start_too_early(confirmed, owner, clock):
    clock.move_to(dhaka(2027, 2, 6, 5, 29, 59))
    expect_error("too_early_to_start", transition, confirmed, "start", owner)


def test_start_on_another_day_too_early(confirmed, owner):
    expect_error("too_early_to_start", transition, confirmed, "start", owner)  # still 5 Feb


def test_start_requested_invalid(requested, owner, clock):
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    expect_error("invalid_transition", transition, requested, "start", owner)


def test_start_pump_busy(running, owner, make_farmer, make_plot, pump, book, clock):
    clock.move_to(dhaka(2027, 2, 6, 6, 5))
    salma = make_farmer("01412000003", "Salma")
    b2 = transition(book(salma, pump, make_plot(salma, pump), D, 2), "confirm", owner)
    clock.move_to(dhaka(2027, 2, 6, 7, 40))
    expect_error("pump_busy", transition, b2, "start", owner)


def test_start_plan_inactive(confirmed, owner, clock, settings):
    settings.SUBSCRIPTION_REQUIRED = True
    set_plan(owner, "UNREGISTERED")
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    expect_error("plan_inactive", transition, confirmed, "start", owner)


# --- pause / resume ---------------------------------------------------------------------------

def test_pause_and_resume(running, owner, clock):
    clock.move_to(dhaka(2027, 2, 6, 6, 47))
    b = transition(running, "pause", owner, reason="power_cut", note="line down")
    assert b.status == "paused"
    ev = b.events.order_by("id").last()
    assert (ev.type, ev.reason, ev.note) == ("pause", "power_cut", "line down")
    clock.move_to(dhaka(2027, 2, 6, 7, 22))
    b = transition(b, "resume", owner)
    assert b.status == "running"


@pytest.mark.parametrize("reason,code", [("", "required"), ("tea_break", "invalid"), ("auto_pause_limit", "invalid")])
def test_pause_reason_required(running, owner, reason, code):
    err = expect_error("validation_error", transition, running, "pause", owner, reason=reason)
    assert err.fields == {"reason": [code]}


def test_resume_while_running_invalid(running, owner):
    expect_error("invalid_transition", transition, running, "resume", owner)


def test_pause_while_paused_invalid(running, owner):
    b = transition(running, "pause", owner, reason="other")
    expect_error("invalid_transition", transition, b, "pause", owner, reason="other")


def test_farmer_cannot_pause(running, farmer):
    expect_error("forbidden", transition, running, "pause", farmer, reason="other")


# --- stop + bill ----------------------------------------------------------------------------------

def test_karim_power_cut_bill(running, owner, pump, clock):
    pump.hourly_rate = 200  # rate change after confirm must not matter (R3)
    pump.save()
    clock.move_to(dhaka(2027, 2, 6, 6, 47))
    b = transition(running, "pause", owner, reason="power_cut")
    clock.move_to(dhaka(2027, 2, 6, 7, 22))
    b = transition(b, "resume", owner)
    clock.move_to(dhaka(2027, 2, 6, 8, 7))
    b = transition(b, "stop", owner)
    assert b.status == "completed"
    assert b.ended_at == dhaka(2027, 2, 6, 8, 7)
    bill = b.bill
    assert (bill.run_seconds, bill.paused_seconds) == (5400, 2100)
    assert (bill.billed_minutes, bill.original_minutes) == (90, 90)
    assert (bill.rate, bill.amount_taka, bill.original_amount_taka) == (100, 150, 150)
    assert bill.status == "pending" and len(bill.code) == 4
    assert bill.issued_at == dhaka(2027, 2, 6, 8, 7)
    assert bill.pump_id == b.pump_id and bill.farmer_id == b.farmer_id
    assert bill.clock_flag is False
    assert AuditLog.objects.filter(action="bill.issue", object_id=str(bill.pk)).exists()
    assert AuditLog.objects.filter(action="booking.stop", object_id=str(b.pk)).exists()


def test_stop_while_paused(running, owner, clock):
    clock.move_to(dhaka(2027, 2, 6, 6, 47))
    b = transition(running, "pause", owner, reason="pump_fault")
    clock.move_to(dhaka(2027, 2, 6, 7, 32))
    b = transition(b, "stop", owner)
    assert b.status == "completed"
    assert (b.bill.billed_minutes, b.bill.paused_seconds, b.bill.amount_taka) == (45, 2700, 75)


def test_system_stop(running, owner, clock):
    clock.move_to(dhaka(2027, 2, 6, 6, 30))
    b = transition(running, "pause", owner, reason="power_cut")
    clock.move_to(dhaka(2027, 2, 6, 7, 31))
    b = transition(b, "stop", None)
    assert b.status == "completed" and b.auto_stopped is True
    ev = b.events.order_by("id").last()
    assert (ev.type, ev.reason, ev.source, ev.actor) == ("stop", "auto_pause_limit", "system", None)
    assert b.bill.billed_minutes == 28
    log = AuditLog.objects.get(action="booking.stop", object_id=str(b.pk))
    assert log.actor is None and log.source == "system"


def test_stop_confirmed_invalid(confirmed, owner):
    expect_error("invalid_transition", transition, confirmed, "stop", owner)


def test_system_cannot_do_owner_actions(confirmed):
    expect_error("forbidden", transition, confirmed, "start", None)


def test_running_turn_survives_plan_lapse(running, owner, clock, settings):
    settings.SUBSCRIPTION_REQUIRED = True
    set_plan(owner, "UNREGISTERED")
    clock.move_to(dhaka(2027, 2, 6, 6, 30))
    b = transition(running, "pause", owner, reason="power_cut")
    clock.move_to(dhaka(2027, 2, 6, 6, 40))
    b = transition(b, "resume", owner)
    clock.move_to(dhaka(2027, 2, 6, 7, 0))
    assert transition(b, "stop", owner).status == "completed"


@pytest.mark.parametrize("action,kwargs", [
    ("pause", {"reason": "other"}), ("resume", {}), ("stop", {}), ("confirm", {}),
    ("start", {}), ("remove", {"reason": "x"}), ("no_show", {}),
])
def test_completed_is_terminal(running, owner, clock, action, kwargs):
    clock.move_to(dhaka(2027, 2, 6, 8, 0))
    b = transition(running, "stop", owner)
    expect_error("invalid_transition", transition, b, action, owner, **kwargs)


def test_cancelled_is_terminal(requested, farmer, owner):
    b = transition(requested, "cancel", farmer)
    expect_error("invalid_transition", transition, b, "confirm", owner)
    expect_error("invalid_transition", transition, b, "cancel", farmer)


# --- event timing (6.3) ------------------------------------------------------------------------------

def test_device_time_used_when_sane(running, owner, clock):
    clock.move_to(dhaka(2027, 2, 6, 6, 50))
    b = transition(running, "pause", owner, reason="power_cut", device_time=dhaka(2027, 2, 6, 6, 47))
    ev = b.events.order_by("id").last()
    assert ev.effective_time == dhaka(2027, 2, 6, 6, 47)
    assert ev.clock_flag is False


def test_device_time_in_future_clamped(running, owner, clock):
    clock.move_to(dhaka(2027, 2, 6, 6, 50))
    b = transition(running, "pause", owner, reason="power_cut", device_time=dhaka(2027, 2, 6, 7, 0))
    assert b.events.order_by("id").last().effective_time == dhaka(2027, 2, 6, 6, 50)
    b = transition(b, "resume", owner, device_time=dhaka(2027, 2, 6, 6, 51, 30))  # within +2 min: kept
    assert b.events.order_by("id").last().effective_time == dhaka(2027, 2, 6, 6, 51, 30)


def test_out_of_order_event(running, owner, clock):
    clock.move_to(dhaka(2027, 2, 6, 6, 50))
    err = expect_error("out_of_order", transition, running, "pause", owner, reason="power_cut",
                       device_time=dhaka(2027, 2, 6, 6, 1))
    assert err.status == 409
    running.refresh_from_db()
    assert running.status == "running"  # nothing changed


def test_clock_flag_marks_bill(confirmed, owner, clock):
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    b = transition(confirmed, "start", owner, device_time=dhaka(2027, 2, 5, 17, 0))  # 13 h behind
    assert b.events.get().clock_flag is True
    b = transition(b, "stop", owner)
    assert b.bill.clock_flag is True


def test_client_uuid_stored(running, owner):
    import uuid

    u = uuid.uuid4()
    b = transition(running, "pause", owner, reason="other", client_uuid=u)
    assert b.events.order_by("id").last().client_uuid == u


# --- append-only ---------------------------------------------------------------------------------------

def test_turn_event_append_only(running):
    ev = running.events.get()
    ev.note = "edited"
    with pytest.raises(RuntimeError):
        ev.save()
    with pytest.raises(RuntimeError):
        ev.delete()


def test_audit_log_append_only(requested):
    log = AuditLog.objects.first()
    with pytest.raises(RuntimeError):
        log.save()
    with pytest.raises(RuntimeError):
        log.delete()


def test_passed_instance_is_refreshed(requested, owner):
    transition(requested, "confirm", owner)
    assert requested.status == "confirmed"


def test_unknown_action(requested, owner):
    with pytest.raises(ValueError):
        transition(requested, "teleport", owner)


def test_turn_event_count(running, owner, clock):
    clock.move_to(dhaka(2027, 2, 6, 6, 10))
    b = transition(running, "pause", owner, reason="other")
    clock.move_to(dhaka(2027, 2, 6, 6, 10) + timedelta(minutes=5))
    b = transition(b, "resume", owner)
    assert list(TurnEvent.objects.filter(booking=b).values_list("type", flat=True)) == ["start", "pause", "resume"]
