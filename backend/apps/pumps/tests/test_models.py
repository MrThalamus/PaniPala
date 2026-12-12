from datetime import date, time

import pytest
from django.core.exceptions import ValidationError

pytestmark = pytest.mark.django_db


def test_slot_count_and_times(pump):
    assert pump.slot_count == 6
    assert pump.slot_times(1) == (time(6, 0), time(8, 0))
    assert pump.slot_times(6) == (time(16, 0), time(18, 0))
    with pytest.raises(ValueError):
        pump.slot_times(7)


def test_slot_count_90_min(pump):
    pump.slot_minutes = 90
    assert pump.slot_count == 8  # 720 // 90
    assert pump.slot_times(2) == (time(7, 30), time(9, 0))


@pytest.mark.parametrize("changes,field", [
    ({"close_time": time(6, 0)}, "close_time"),
    ({"close_time": time(7, 0)}, "close_time"),             # shorter than one 120-min slot
    ({"season_end": date(2026, 11, 30)}, "season_end"),
    ({"hourly_rate": 0}, "hourly_rate"),
    ({"hourly_rate": 2001}, "hourly_rate"),
])
def test_pump_validation(pump, changes, field):
    for k, v in changes.items():
        setattr(pump, k, v)
    with pytest.raises(ValidationError) as e:
        pump.full_clean()
    assert field in e.value.message_dict


def test_valid_pump_passes_full_clean(pump):
    pump.full_clean()


def test_plot_number(farmer, pump, make_plot):
    p1 = make_plot(farmer, pump, "উত্তর জমি", 66)
    p2 = make_plot(farmer, pump, "দক্ষিণ জমি", 50, is_default=False)
    assert (p1.number, p2.number) == (1, 2)
