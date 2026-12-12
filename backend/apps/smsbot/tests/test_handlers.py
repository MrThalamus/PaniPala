"""SMS commands end-to-end through handle_inbound and the dev simulator (Phase 9).
Clock fixture: 2027-02-05 10:00 Dhaka (Friday). Pump slots: 1) 06-08 2) 08-10 3) 10-12 4) 12-14 5) 14-16 6) 16-18."""

from datetime import date

import pytest
from rest_framework.test import APIClient

from apps.applink.models import SmsMessage
from apps.billing.models import Bill
from apps.bookings.models import Booking, TurnEvent
from apps.bookings.state import transition
from apps.smsbot.handlers import handle_inbound
from conftest import dhaka

pytestmark = pytest.mark.django_db

KARIM = "8801912000002"
SALMA = "8801412000003"
RAHIM = "8801912000001"


@pytest.fixture(autouse=True)
def sms_settings(settings):
    settings.APPLINK_MODE = "mock"
    settings.SMS_ENABLED = True
    settings.SMS_FORCE_ENGLISH = False
    settings.SMS_KEYWORD = "PANI"
    settings.SMS_KEYWORD_REQUIRED = True
    settings.SUBSCRIPTION_REQUIRED = True
    settings.DEV_TOOLS_ENABLED = True
    settings.FRONTEND_URL = "https://panipala.example"


@pytest.fixture
def salma(make_farmer, make_plot, pump):
    s = make_farmer("01412000003", "Salma Begum")
    make_plot(s, pump, "জমি", 33)
    return s


def confirmed_booking(owner, farmer, pump, plot, d=date(2027, 2, 6), slot=1):
    b = transition(None, "create", farmer, pump=pump, plot=plot, date=d, slot_no=slot)
    return transition(b, "confirm", owner)


# --- general -----------------------------------------------------------------------------------------

def test_unregistered_sender(db):
    assert handle_inbound("8801712999999", "PANI HELP") == "PaniPala অ্যাপে নিবন্ধন করুন: https://panipala.example"


def test_inactive_user_treated_as_unregistered(farmer):
    farmer.is_active = False
    farmer.save()
    assert handle_inbound(KARIM, "PANI HELP").startswith("PaniPala অ্যাপে নিবন্ধন")


@pytest.mark.parametrize("text", ["HELP", "PANI JUMP", "PANI SLOT", "hello", "PANI NO AB23 x"])
def test_unknown_or_malformed_gets_help_and_changes_nothing(clock, farmer, plot, text):
    r = handle_inbound(KARIM, text)
    assert r.startswith("PaniPala: PANI SLOT <তারিখ>")
    assert not Booking.objects.exists()


def test_help_per_role_and_language(farmer, owner, settings):
    assert handle_inbound(KARIM, "PANI HELP").startswith("PaniPala: PANI SLOT")
    assert handle_inbound(RAHIM, "PANI HELP").startswith("PaniPala: PANI LIST")
    settings.SMS_FORCE_ENGLISH = True
    assert handle_inbound(KARIM, "pani help").startswith("PaniPala: PANI SLOT <day>")


def test_farmer_using_owner_command(farmer):
    assert handle_inbound(KARIM, "PANI STOP") == "PaniPala: এই কমান্ড আপনার জন্য নয়। PANI HELP পাঠান।"


def test_owner_using_farmer_command(owner):
    assert handle_inbound(RAHIM, "PANI DUE").startswith("PaniPala: এই কমান্ড আপনার জন্য নয়")


def test_keyword_not_required(settings, farmer):
    settings.SMS_KEYWORD_REQUIRED = False
    assert handle_inbound(KARIM, "HELP").startswith("PaniPala: PANI SLOT")


# --- farmer commands -----------------------------------------------------------------------------------

def test_slot(clock, farmer, plot, owner, pump):
    confirmed_booking(owner, farmer, pump, plot, slot=2)
    r = handle_inbound(KARIM, "PANI SLOT 6")
    assert r == "PaniPala 6 Feb: 1) 06-08 3) 10-12 4) 12-14 5) 14-16 6) 16-18"


def test_slot_bangla_digits_and_today(clock, farmer, plot):
    assert handle_inbound(KARIM, "PANI SLOT ৫") == "PaniPala 5 Feb: 4) 12-14 5) 14-16 6) 16-18"


def test_slot_day_outside_window(clock, farmer, plot):
    # today 5 Feb .. 19 Feb: day 25 is not in the window, day 4 is next month (outside)
    assert handle_inbound(KARIM, "PANI SLOT 25") == "PaniPala: আগামী ১৪ দিনে এই তারিখ নেই।"
    assert handle_inbound(KARIM, "PANI SLOT 4") == "PaniPala: আগামী ১৪ দিনে এই তারিখ নেই।"


def test_slot_needs_plot_with_pump(clock, farmer, make_plot):
    assert handle_inbound(KARIM, "PANI SLOT 6") == "PaniPala: এই নম্বরে আপনার জমি নেই। অ্যাপে জমি যোগ করুন।"
    make_plot(farmer, None)
    assert handle_inbound(KARIM, "PANI SLOT 6").startswith("PaniPala: আপনার জমির সাথে কোনো পাম্প")


def test_book_shows_in_owner_inbox(clock, owner, salma, pump):
    r = handle_inbound(SALMA, "PANI BOOK 6 4")
    b = Booking.objects.get()
    assert (b.farmer, b.slot_no, b.date, b.source, b.status) == (salma, 4, date(2027, 2, 6), "sms", "requested")
    assert r == f"PaniPala: বুকিং {b.code} - 6 Feb 12:00-14:00। মালিকের নিশ্চিত করার অপেক্ষায়।"
    c = APIClient()
    c.force_authenticate(owner)
    inbox = c.get("/api/bookings/", {"status": "requested"}).json()["results"]
    assert [x["code"] for x in inbox] == [b.code]


def test_book_with_plot_number(clock, farmer, pump, make_plot):
    make_plot(farmer, pump, "A", 10)
    p2 = make_plot(farmer, pump, "B", 20, is_default=False)
    handle_inbound(KARIM, "PANI BOOK 6 3 2")
    assert Booking.objects.get().plot == p2
    assert handle_inbound(KARIM, "PANI BOOK 6 4 9").startswith("PaniPala: এই নম্বরে আপনার জমি নেই")


def test_book_errors(clock, owner, farmer, plot, salma, settings):
    handle_inbound(KARIM, "PANI BOOK 6 4")
    assert handle_inbound(SALMA, "PANI BOOK 6 4").startswith("PaniPala: স্লটটি আগেই বুক হয়েছে")
    assert handle_inbound(SALMA, "PANI BOOK 6 9").startswith("PaniPala: এই স্লট নেওয়া যাবে না")
    assert handle_inbound(SALMA, "PANI BOOK 5 1").startswith("PaniPala: এই স্লট নেওয়া যাবে না")  # past
    from apps.subscriptions.models import Subscription

    Subscription.objects.filter(owner=owner).update(status="UNREGISTERED")
    assert handle_inbound(SALMA, "PANI BOOK 7 1").startswith("PaniPala: মালিকের প্ল্যান বন্ধ")


def test_cancel(clock, owner, farmer, plot, pump, salma):
    b = confirmed_booking(owner, farmer, pump, plot, slot=3)
    assert handle_inbound(SALMA, f"PANI CANCEL {b.code}") == "PaniPala: এই কোডে আপনার কোনো বুকিং নেই।"
    assert handle_inbound(KARIM, f"pani cancel {b.code.lower()}") == f"PaniPala: বুকিং {b.code} বাতিল হয়েছে।"
    b.refresh_from_db()
    assert b.status == "cancelled"


def test_cancel_too_late(clock, owner, farmer, plot, pump):
    b = confirmed_booking(owner, farmer, pump, plot, slot=1)
    clock.move_to(dhaka(2027, 2, 6, 5, 0))
    assert handle_inbound(KARIM, f"PANI CANCEL {b.code}").startswith("PaniPala: স্লট শুরুর ২ ঘণ্টার কম বাকি")


def test_status(clock, owner, farmer, plot, pump, salma):
    assert handle_inbound(KARIM, "PANI STATUS") == "PaniPala: কোনো আসন্ন পালা নেই।"
    s_plot = salma.plots.get()
    confirmed_booking(owner, salma, pump, s_plot, slot=1)
    b = confirmed_booking(owner, farmer, pump, plot, slot=3)
    assert handle_inbound(KARIM, "PANI STATUS") == f"PaniPala: 6 Feb 10:00-12:00 {b.code} - নিশ্চিত। আপনার আগে 1 জন।"


def _finished_bill(owner, farmer, pump, plot, clock) -> Bill:
    b = confirmed_booking(owner, farmer, pump, plot, slot=1)
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    b = transition(b, "start", owner)
    clock.move_to(dhaka(2027, 2, 6, 7, 30))
    transition(b, "stop", owner)
    return Bill.objects.get(booking=b)


def test_ok_accepts_bill(clock, owner, farmer, plot, pump, salma):
    bill = _finished_bill(owner, farmer, pump, plot, clock)
    assert handle_inbound(SALMA, f"PANI OK {bill.code}") == "PaniPala: এই বিলটি আপনার নয়।"
    assert handle_inbound(KARIM, "PANI OK ZZZZ") == "PaniPala: এই কোডে কোনো বিল নেই।"
    assert handle_inbound(KARIM, f"PANI OK {bill.code}") == f"PaniPala: বিল {bill.code} (150৳) মেনে নেওয়া হয়েছে। ধন্যবাদ।"
    bill.refresh_from_db()
    assert bill.status == "accepted"
    assert handle_inbound(KARIM, f"PANI OK {bill.code}").startswith("PaniPala: এই অবস্থায়")


def test_no_disputes_bill(clock, owner, farmer, plot, pump):
    bill = _finished_bill(owner, farmer, pump, plot, clock)
    assert handle_inbound(KARIM, f"PANI NO {bill.code} 90") == "PaniPala: মিনিট বিলের 90 মিনিটের কম হতে হবে।"
    r = handle_inbound(KARIM, f"PANI NO {bill.code} 80")
    assert r == f"PaniPala: বিল {bill.code}-এ আপনার আপত্তি (80 মিনিট) মালিকের কাছে গেছে।"
    bill.refresh_from_db()
    assert (bill.status, bill.claimed_minutes, bill.dispute_reason) == ("disputed", 80, "SMS")
    assert SmsMessage.objects.filter(kind="bill_disputed", phone=RAHIM).exists()


def test_due(clock, owner, farmer, plot, pump, settings):
    assert handle_inbound(KARIM, "PANI DUE") == "PaniPala: আপনার কোনো বাকি নেই।"
    bill = _finished_bill(owner, farmer, pump, plot, clock)
    handle_inbound(KARIM, f"PANI OK {bill.code}")
    assert handle_inbound(KARIM, "PANI DUE") == f"PaniPala বাকি: {pump.name}: 150৳"
    farmer.language = "en"
    farmer.save()
    assert handle_inbound(KARIM, "PANI DUE") == f"PaniPala dues: {pump.name}: 150 Tk"


# --- owner commands ------------------------------------------------------------------------------------

def test_list(clock, owner, farmer, plot, pump, salma):
    assert handle_inbound(RAHIM, "PANI LIST") == "PaniPala: আজ কোনো নিশ্চিত পালা নেই।"
    b = confirmed_booking(owner, farmer, pump, plot, d=date(2027, 2, 5), slot=5)
    assert handle_inbound(RAHIM, "PANI LIST") == f"PaniPala আজ: 14-16 {b.code} Karim"


def test_owner_sms_turn_produces_same_bill_as_app(clock, owner, farmer, plot, pump):
    """Karim example through SMS: start 06:02, pause 06:47 (CUT), resume 07:22, stop 08:07 -> 90 min / 150."""
    b = confirmed_booking(owner, farmer, pump, plot, slot=1)
    clock.move_to(dhaka(2027, 2, 6, 6, 2))
    assert handle_inbound(RAHIM, f"PANI START {b.code}") == "PaniPala: Karim-এর পালা চালু (06:02)।"
    clock.move_to(dhaka(2027, 2, 6, 6, 47))
    assert handle_inbound(RAHIM, "PANI PAUSE CUT") == "PaniPala: পালা বিরতিতে (বিদ্যুৎ নেই)।"
    clock.move_to(dhaka(2027, 2, 6, 7, 22))
    assert handle_inbound(RAHIM, "PANI RESUME") == "PaniPala: পালা আবার চালু।"
    clock.move_to(dhaka(2027, 2, 6, 8, 7))
    bill_reply = handle_inbound(RAHIM, "PANI STOP")
    bill = Bill.objects.get(booking=b)
    assert (bill.billed_minutes, bill.amount_taka, bill.paused_seconds) == (90, 150, 2100)
    assert bill_reply == f"PaniPala: পালা বন্ধ। বিল {bill.code}: 90 মিনিট = 150৳।"
    assert set(TurnEvent.objects.filter(booking=b).values_list("source", flat=True)) == {"sms"}
    assert SmsMessage.objects.filter(kind="bill_issued", phone=KARIM).exists()


def test_owner_commands_without_running_turn(clock, owner):
    for cmd in ("PANI PAUSE", "PANI RESUME", "PANI STOP"):
        assert handle_inbound(RAHIM, cmd) == "PaniPala: এখন কোনো পালা চলছে না।"


def test_pause_with_two_running_turns_says_use_app(clock, owner, farmer, plot, pump, make_owner, salma):
    from apps.pumps.models import Pump

    pump2 = Pump.objects.create(owner=owner, name="Pump 2", village="X", upazila="Y", power_source="diesel",
                                hourly_rate=80, season_start=pump.season_start, season_end=pump.season_end)
    b1 = confirmed_booking(owner, farmer, pump, plot, slot=1)
    from apps.pumps.models import Plot

    s_plot = Plot.objects.create(farmer=salma, pump=pump2, name="s", area_decimal=10)
    b2 = confirmed_booking(owner, salma, pump2, s_plot, slot=1)
    clock.move_to(dhaka(2027, 2, 6, 6, 0))
    transition(b1, "start", owner)
    transition(b2, "start", owner)
    assert handle_inbound(RAHIM, "PANI PAUSE") == "PaniPala: একাধিক পালা চলছে, অ্যাপ ব্যবহার করুন।"
    assert not TurnEvent.objects.filter(type="pause").exists()


def test_start_errors(clock, owner, farmer, plot, pump, make_owner):
    b = confirmed_booking(owner, farmer, pump, plot, slot=1)
    assert handle_inbound(RAHIM, f"PANI START {b.code}") == "PaniPala: স্লট শুরুর ৩০ মিনিট আগে থেকে চালু করা যায়।"
    make_owner("01912000009", "Other")
    assert handle_inbound("8801912000009", f"PANI START {b.code}") == "PaniPala: এই কোডে আপনার কোনো বুকিং নেই।"


# --- through the webhook and the dev simulator -----------------------------------------------------------

def test_dev_simulator_and_webhook_reply(clock, farmer, plot, settings):
    settings.APPLINK_WEBHOOK_SECRET = "s3cret"
    c = APIClient()
    res = c.post("/api/dev/sms/inbound/", {"phone": "01912000002", "message": "PANI SLOT ৬"}, format="json")
    assert res.json()["reply"].startswith("PaniPala 6 Feb: 1) 06-08")
    res = c.post("/api/applink/sms/receive/?token=s3cret",
                 {"sourceAddress": "tel:8801912000002", "message": "PANI BOOK 6 2", "requestId": "R1"}, format="json")
    assert res.json()["statusCode"] == "S1000"
    b = Booking.objects.get()
    assert SmsMessage.objects.filter(direction="out", kind="sms_reply", body__contains=b.code).exists()


def test_replies_fit_two_segments(clock, owner, farmer, plot, pump, make_farmer, make_plot):
    long_pump_name = "খুব লম্বা নামের পাম্প " * 6
    pump.name = long_pump_name
    pump.save()
    for i in range(3):
        f = make_farmer(f"0171300000{i}", f"Farmer number {i} with a long name")
        confirmed_booking(owner, f, pump, make_plot(f, pump), d=date(2027, 2, 5), slot=4 + i)
    r = handle_inbound(RAHIM, "PANI LIST")
    assert len(r) <= 306
    bill = _finished_bill(owner, farmer, pump, plot, clock)
    handle_inbound(KARIM, f"PANI OK {bill.code}")
    due = handle_inbound(KARIM, "PANI DUE")
    assert len(due) <= 134 and due.endswith("…")
