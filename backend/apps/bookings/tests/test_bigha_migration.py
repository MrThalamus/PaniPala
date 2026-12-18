"""docs/BIGHA_MODE.md 3.5: migrating a database that already holds hourly data needs no manual step."""

from datetime import date, datetime, time, timezone

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

BEFORE = [("pumps", "0001_initial"), ("bookings", "0001_initial"), ("billing", "0001_initial")]
AFTER = [("pumps", "0002_bigha_mode"), ("bookings", "0003_backfill_run_record"), ("billing", "0002_bigha_mode")]


def _migrate(targets):
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(targets)
    return executor.loader.project_state(targets).apps


@pytest.mark.django_db(transaction=True)
def test_existing_rows_become_hourly_and_turn_with_run_record():
    old = _migrate(BEFORE)
    User = old.get_model("accounts", "User")
    owner = User.objects.create(phone="8801912000901", role="owner", name="Owner")
    farmer = User.objects.create(phone="8801912000902", role="farmer", name="Farmer")
    Pump = old.get_model("pumps", "Pump")
    pump = Pump.objects.create(owner=owner, name="P", village="V", upazila="U", power_source="electric",
                               hourly_rate=100, season_start=date(2027, 1, 1), season_end=date(2027, 4, 30))
    plot = old.get_model("pumps", "Plot").objects.create(farmer=farmer, pump=pump, name="Field", area_decimal=99)
    Booking = old.get_model("bookings", "Booking")
    at = datetime(2027, 2, 6, 0, 0, tzinfo=timezone.utc)
    done = Booking.objects.create(code="AAAA", pump=pump, farmer=farmer, plot=plot, date=date(2027, 2, 6), slot_no=1,
                                  slot_start=at, slot_end=at, status="completed", locked_rate=100)
    open_b = Booking.objects.create(code="BBBB", pump=pump, farmer=farmer, plot=plot, date=date(2027, 2, 7),
                                    slot_no=1, slot_start=at, slot_end=at, status="confirmed", locked_rate=100)
    old.get_model("billing", "Bill").objects.create(
        code="CCCC", booking=done, pump=pump, farmer=farmer, run_seconds=5400, paused_seconds=2100,
        billed_minutes=90, original_minutes=90, rate=100, amount_taka=150, original_amount_taka=150, issued_at=at)

    try:
        new = _migrate(AFTER)
        assert new.get_model("pumps", "Pump").objects.get(pk=pump.pk).billing_mode == "hourly"
        assert new.get_model("pumps", "Pump").objects.get(pk=pump.pk).installments == 1
        NewBooking = new.get_model("bookings", "Booking")
        b = NewBooking.objects.get(pk=done.pk)
        assert (b.billing_mode, b.run_seconds, b.paused_seconds, b.agreement_id) == ("hourly", 5400, 2100, None)
        assert NewBooking.objects.get(pk=open_b.pk).run_seconds is None
        bill = new.get_model("billing", "Bill").objects.get(code="CCCC")
        assert (bill.kind, bill.agreement_id, bill.installment_no) == ("turn", None, None)
    finally:
        _migrate(_latest())


def _latest():
    executor = MigrationExecutor(connection)
    return [key for key in executor.loader.graph.leaf_nodes()]
