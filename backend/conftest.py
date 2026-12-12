from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import pytest
import time_machine

DHAKA = ZoneInfo("Asia/Dhaka")


def dhaka(y, m, d, hh=0, mm=0, ss=0) -> datetime:
    return datetime(y, m, d, hh, mm, ss, tzinfo=DHAKA)


@pytest.fixture
def api_client():
    from rest_framework.test import APIClient

    return APIClient()


@pytest.fixture
def clock():
    """Frozen clock starting 2027-02-05 10:00 Dhaka. Use clock.move_to(dhaka(...))."""
    with time_machine.travel(dhaka(2027, 2, 5, 10, 0), tick=False) as traveller:
        yield traveller


@pytest.fixture
def make_owner(db):
    from apps.accounts.models import User
    from apps.subscriptions.models import Subscription

    def _make(phone="01912000001", name="Rahim Mia", plan="REGISTERED"):
        user = User.objects.create_user(phone, role="owner", name=name)
        Subscription.objects.create(owner=user, status=plan)
        return user

    return _make


@pytest.fixture
def make_farmer(db):
    from apps.accounts.models import User

    def _make(phone="01912000002", name="Karim"):
        return User.objects.create_user(phone, role="farmer", name=name)

    return _make


@pytest.fixture
def owner(make_owner):
    return make_owner()


@pytest.fixture
def farmer(make_farmer):
    return make_farmer()


@pytest.fixture
def pump(owner):
    from apps.pumps.models import Pump

    return Pump.objects.create(
        owner=owner, name="রহিম মিয়ার পাম্প", village="Sherpur", upazila="Sherpur", district="Bogura",
        power_source="electric", hourly_rate=100, slot_minutes=120,
        open_time=time(6, 0), close_time=time(18, 0),
        season_start=date(2026, 12, 1), season_end=date(2027, 5, 31),
    )


@pytest.fixture
def make_plot(db):
    from apps.pumps.models import Plot

    def _make(farmer, pump=None, name="উত্তর জমি", area_decimal=66, is_default=True):
        return Plot.objects.create(farmer=farmer, pump=pump, name=name, area_decimal=area_decimal,
                                   is_default=is_default)

    return _make


@pytest.fixture
def plot(make_plot, farmer, pump):
    return make_plot(farmer, pump)


@pytest.fixture
def book(db):
    """book(farmer, pump, plot, date, slot_no) -> Booking via the state machine."""
    from apps.bookings.state import transition

    def _book(farmer, pump, plot, d=date(2027, 2, 6), slot_no=1):
        return transition(None, "create", farmer, pump=pump, plot=plot, date=d, slot_no=slot_no)

    return _book
