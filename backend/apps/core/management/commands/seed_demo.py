"""Demo data (MASTER_PROMPT Phase 13): `python manage.py seed_demo [--reset] [--force]`.

Builds Rahim Mia's pump, five farmers, the past 10 days of turns and today's live set-up by replaying every
step through the real services under a travelling clock (time-machine). Bills, SMS history, notifications
and the audit log are therefore exactly what the app itself would have produced.

Seeding always runs with the mock Applink adapter, so no real SMS is ever sent to the demo numbers.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

import time_machine
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q
from django.test.utils import override_settings
from django.utils import timezone

from apps.core import timeutil

ADMIN_PHONE = "8801900000000"
OWNER = ("8801912000001", "Rahim Mia")
FARMERS = {
    "karim": ("8801912000002", "Karim"),
    "salma": ("8801412000003", "Salma Begum"),
    "jamal": ("8801912000004", "Jamal"),
    "rina": ("8801412000005", "Rina"),
    "habib": ("8801712000006", "Habib"),  # Robi number: shows the "Applink works with Banglalink" warning
}
DEMO_PHONES = [ADMIN_PHONE, OWNER[0], *(p for p, _ in FARMERS.values())]

SEASON_START = date(2026, 12, 1)
SEASON_END = date(2027, 5, 31)
TODAY_TURN_DONE = time(8, 12)  # Karim's power-cut turn of today ends 08:07
EARLY_MORNING_NOTE = "Run before 08:12: Karim's power-cut turn is placed on yesterday (still a pending ৳150 bill)."

# Per-bigha (season) demo, docs/BIGHA_MODE.md Step 5: Rahim's second pump and Salma's 2-bigha boro plot.
BIGHA_PUMP_NAME = "রহিমের পাম্প ২ (বোরো চুক্তি)"
BIGHA_RATE, BIGHA_INSTALLMENTS = 1500, 2
SALMA_BORO_PLOT = ("বোরো জমি", 66)  # 2 bigha -> season ৳3000, installment 1 ৳1500
SALMA_BORO_PAID = 1000  # part of installment 1
# (key, days ago, slot, events): two finished turns with pauses -> a real run record and hours per bigha
BIGHA_TURNS = [
    ("b1", 9, 1, [("start", 2), ("pause", 40, "power_cut"), ("resume", 65), ("stop", 118)]),
    ("b2", 4, 2, [("start", 0), ("pause", 50, "pump_fault"), ("resume", 70), ("stop", 125)]),
]

# plot key -> (farmer key, name, area in decimal, default)
PLOTS = {
    "karim_north": ("karim", "উত্তর জমি", 66, True),
    "karim_south": ("karim", "দক্ষিণ জমি", 50, False),
    "salma": ("salma", "বাড়ির পাশের জমি", 33, True),
    "jamal": ("jamal", "পূর্ব জমি", 40, True),
    "rina": ("rina", "খালপাড়ের জমি", 33, True),
    "habib": ("habib", "নদীর ধারের জমি", 45, True),
}


@dataclass
class Turn:
    """A past turn. `events` are (type, minutes after slot start[, pause reason])."""

    key: str
    day: int  # days before today (1 = yesterday)
    slot: int
    plot: str
    events: list
    fate: list = field(default_factory=list)  # bill steps: (kind, hours after stop, *args)


# Past 10 days: 12 completed turns with bills in every status (MASTER_PROMPT Phase 13).
PAST_TURNS = [
    Turn("t1", 10, 1, "karim_north", [("start", 3), ("stop", 118)], [("accept", 3)]),
    Turn("t2", 10, 3, "jamal", [("start", 0), ("pause", 40, "power_cut"), ("resume", 60), ("stop", 110)]),
    Turn("t3", 9, 2, "rina", [("start", 5), ("stop", 105)], [("accept", 5)]),
    Turn("t4", 8, 1, "salma", [("start", 1), ("pause", 30, "power_cut"), ("resume", 60), ("stop", 111)],
         [("dispute", 2, 70, "বিদ্যুৎ চলে যাওয়ার পরও সময় ধরা হয়েছে"), ("adjust", 6, "ঠিক আছে, ৭০ মিনিট ধরলাম")]),
    Turn("t5", 8, 4, "habib", [("start", 0), ("stop", 110)]),
    Turn("t6", 7, 2, "karim_south", [("start", 4), ("stop", 99)], [("sms_ok", 1)]),
    Turn("t7", 6, 3, "jamal", [("start", 2), ("pause", 50, "pump_fault"), ("resume", 65), ("stop", 122)],
         [("dispute", 3, 90, "পাম্প নষ্ট থাকার সময়ও ধরা হয়েছে"),
          ("keep", 8, "পাম্প বন্ধের সময় আগেই বাদ দেওয়া হয়েছে")]),
    Turn("t9", 5, 2, "karim_north", [("start", 3), ("pause", 33, "power_cut"), ("resume", 58), ("stop", 118)],
         [("accept", 2)]),
    Turn("t10", 4, 5, "salma", [("start", 0), ("stop", 60)], [("sms_ok", 4)]),
    Turn("t11", 2, 1, "habib", [("start", 5), ("stop", 105)]),  # stays pending (reminder sent after 24 h)
    Turn("t12", 2, 3, "jamal", [("start", 0), ("stop", 85)], [("dispute", 2, 70, "মিটারের সময়ের সাথে মেলেনি")]),
    Turn("t13", 1, 3, "karim_north", [("start", 2), ("pause", 20, "power_cut"), ("resume", 35), ("stop", 117)],
         [("accept", 3)]),
]

# Karim's power-cut example (shared/billing_cases.json "karim_power_cut"): 90 min x ৳100/h = ৳150.
KARIM_POWER_CUT = [("start", 2), ("pause", 47, "power_cut"), ("resume", 82), ("stop", 127)]


class Timeline:
    """Steps sorted by time, each run with the clock frozen at its moment."""

    def __init__(self, now: datetime):
        self.now = now
        self.steps: list[tuple[datetime, int, object]] = []

    def at(self, when: datetime, fn) -> None:
        if when > self.now:
            raise CommandError(f"seed_demo bug: step scheduled in the future ({when:%Y-%m-%d %H:%M})")
        self.steps.append((when, len(self.steps), fn))

    def at_if_past(self, when: datetime, fn) -> None:
        if when <= self.now:
            self.at(when, fn)

    def run(self) -> None:
        for when, _, fn in sorted(self.steps, key=lambda s: (s[0], s[1])):
            with time_machine.travel(when, tick=False):
                fn()


class DemoSeed:
    def __init__(self, now: datetime):
        self.now = now
        self.today = timeutil.localdate(now)
        self.tl = Timeline(now)
        self.users: dict = {}
        self.plots: dict = {}
        self.bookings: dict = {}
        self.pump = None
        self.bigha_pump = None
        self.notes: list[str] = []

    # --- helpers ----------------------------------------------------------------------------------

    def day(self, days_ago: int) -> date:
        return self.today - timedelta(days=days_ago)

    def at_time(self, d: date, hh: int, mm: int = 0) -> datetime:
        return timeutil.local_dt(d, time(hh, mm))

    def slot_start(self, d: date, slot: int) -> datetime:
        start, _ = self.pump_slot_times(slot)
        return timeutil.local_dt(d, start)

    def pump_slot_times(self, slot: int):
        # 06:00-18:00, 120 min slots (known before the pump exists, so steps can be scheduled up front)
        start = 6 * 60 + (slot - 1) * 120
        end = start + 120
        return time(start // 60, start % 60), time(end // 60, end % 60)

    def farmer_of(self, plot_key: str):
        return self.users[PLOTS[plot_key][0]] if plot_key in PLOTS else self.plots[plot_key].farmer

    # --- steps --------------------------------------------------------------------------------------

    def setup(self) -> None:
        start = self.at_time(self.day(12), 9)
        self.tl.at(start, self._create_people)

    def _create_people(self) -> None:
        from apps.accounts.models import User
        from apps.pumps.services import create_plot, create_pump
        from apps.subscriptions.models import Subscription
        from apps.subscriptions.services import subscribe

        now = timeutil.now()
        User.objects.create_superuser(ADMIN_PHONE, password=settings.DEMO_ADMIN_PASSWORD, name="PaniPala Admin")
        owner = User.objects.create_user(OWNER[0], role="owner", name=OWNER[1], language="bn", otp_verified_at=now)
        self.users["owner"] = owner
        for key, (phone, name) in FARMERS.items():
            self.users[key] = User.objects.create_user(phone, role="farmer", name=name, language="bn",
                                                       otp_verified_at=now)

        subscribe(owner)  # mock Applink answers REGISTERED and calls the notify handler
        Subscription.objects.filter(owner=owner).exclude(status="REGISTERED").update(status="REGISTERED")

        self.pump = create_pump(owner, {
            "name": "রহিম মিয়ার পাম্প", "village": "Sherpur", "upazila": "Sherpur", "district": "Bogura",
            "power_source": "electric", "hourly_rate": 100, "slot_minutes": 120,
            "open_time": time(6, 0), "close_time": time(18, 0),
            # Keeps the spec season, widened only if the demo is seeded outside it.
            "season_start": min(SEASON_START, self.day(12)),
            "season_end": max(SEASON_END, self.today + timedelta(days=15)),
        })
        for key, (farmer_key, name, area, default) in PLOTS.items():
            self.plots[key] = create_plot(self.users[farmer_key], {
                "name": name, "area_decimal": area, "pump": self.pump, "is_default": default})

    def booking(self, key: str, d: date, slot: int, plot_key: str, created: datetime,
                confirmed: datetime | None, bigha: bool = False) -> None:
        from apps.bookings.services import confirm_booking, create_booking

        def _create():
            pump = self.bigha_pump if bigha else self.pump
            self.bookings[key] = create_booking(self.farmer_of(plot_key), pump, self.plots[plot_key], d, slot)

        def _confirm():
            self.bookings[key] = confirm_booking(self.bookings[key], self.users["owner"])

        self.tl.at(created, _create)
        if confirmed is not None:
            self.tl.at(confirmed, _confirm)
            # jobs runner: turn_next SMS 10 min before the slot (only for still-confirmed bookings)
            self.tl.at_if_past(self.slot_start(d, slot) - timedelta(minutes=10), self._run_next_turn_alerts)

    def _run_next_turn_alerts(self) -> None:
        from apps.core.jobs import send_next_turn_alerts

        send_next_turn_alerts()

    def _run_bill_jobs(self) -> None:
        from apps.core.jobs import auto_accept_bills, bill_reminders

        bill_reminders()
        auto_accept_bills()

    def turn(self, key: str, d: date, slot: int, plot_key: str, events: list, fate: list, bigha: bool = False) -> None:
        from apps.bookings.services import turn_event

        start = self.slot_start(d, slot)
        self.booking(key, d, slot, plot_key, created=self.at_time(d - timedelta(days=1), 18, slot * 5),
                     confirmed=self.at_time(d - timedelta(days=1), 19, slot * 5), bigha=bigha)

        def _event(type_, reason=""):
            def run():
                self.bookings[key], _ = turn_event(self.bookings[key], self.users["owner"], type_, reason=reason)
            return run

        stop_at = start
        for ev in events:
            type_, minutes = ev[0], ev[1]
            reason = ev[2] if len(ev) > 2 else ""
            when = start + timedelta(minutes=minutes)
            self.tl.at(when, _event(type_, reason))
            stop_at = when

        for step in fate:
            self.tl.at(stop_at + timedelta(hours=step[1]), self._bill_step(key, step))
        # jobs runner: R7 reminder after 24 h and auto-accept after 72 h for bills nobody answered
        for hours in (24, 72):
            self.tl.at_if_past(stop_at + timedelta(hours=hours, minutes=1), self._run_bill_jobs)

    def _bill_step(self, key: str, step: tuple):
        from apps.applink.webhooks import process_inbound_sms
        from apps.billing.services import accept_bill, dispute_bill, resolve_bill

        kind = step[0]

        def run():
            bill = self.bookings[key].bill
            bill.refresh_from_db()
            farmer, owner = bill.farmer, self.users["owner"]
            if kind == "accept":
                accept_bill(bill, farmer)
            elif kind == "sms_ok":
                process_inbound_sms(farmer.phone, f"{settings.SMS_KEYWORD} OK {bill.code}")
            elif kind == "dispute":
                dispute_bill(bill, farmer, step[2], step[3])
            elif kind in ("adjust", "keep"):
                resolve_bill(bill, owner, kind, step[2])
        return run

    def past(self) -> None:
        from apps.bookings.services import no_show, remove_booking

        for t in PAST_TURNS:
            self.turn(t.key, self.day(t.day), t.slot, t.plot, t.events, t.fate)

        # Rina's no-show (5 days ago, slot 1)
        d = self.day(5)
        self.booking("noshow", d, 1, "rina", self.at_time(d - timedelta(days=1), 18, 30),
                     self.at_time(d - timedelta(days=1), 19, 30))

        def _no_show():
            self.bookings["noshow"] = no_show(self.bookings["noshow"], self.users["owner"])
        self.tl.at(self.slot_start(d, 1) + timedelta(minutes=20), _no_show)

        # Rina's booking for yesterday, removed by the owner the evening before
        d = self.day(1)
        self.booking("removed", d, 4, "rina", self.at_time(self.day(3), 19), self.at_time(self.day(3), 19, 30))

        def _remove():
            self.bookings["removed"] = remove_booking(self.bookings["removed"], self.users["owner"],
                                                      "পাম্পের মোটর মেরামত চলবে")
        self.tl.at(self.at_time(self.day(2), 20), _remove)

        self.payments()

    def payments(self) -> None:
        from apps.applink.webhooks import process_inbound_sms
        from apps.billing.services import claim_payment, record_payment, remind_dues

        def amount(*keys):
            total = 0
            for k in keys:
                bill = self.bookings[k].bill
                bill.refresh_from_db()
                total += bill.amount_taka
            return total

        def record(farmer_key, method, keys=(), fixed=None, trx="", note=""):
            def run():
                taka = fixed if fixed is not None else amount(*keys)
                record_payment(self.users["owner"], self.pump, self.users[farmer_key], taka, method,
                               bkash_trx_id=trx, note=note)
            return run

        def claim():
            claim_payment(self.users["salma"], self.pump, amount("t10"), "bkash", bkash_trx_id="9C4D7K2QXM",
                          note="বিকাশে পাঠিয়েছি")

        self.tl.at(self.at_time(self.day(9), 18), record("rina", "bkash", ["t3"], trx="8B7Q2M9XA1"))
        self.tl.at(self.at_time(self.day(7), 19), record("karim", "cash", ["t1"], note="নগদ"))
        self.tl.at(self.at_time(self.day(6), 17), record("salma", "cash", ["t4"]))
        self.tl.at(self.at_time(self.day(6), 18), record("habib", "cash", fixed=100, note="আংশিক"))
        self.tl.at(self.at_time(self.day(5), 18), record("jamal", "cash", fixed=100, note="আংশিক"))
        self.tl.at(self.at_time(self.day(4), 18), record("karim", "bkash", ["t6", "t9"], trx="7A1N5W3ZQE"))
        self.tl.at(self.at_time(self.day(3), 20), claim)  # farmer_claimed: waits for Rahim to confirm

        def remind_habib():
            remind_dues(self.users["owner"], self.pump, self.users["habib"])

        def karim_due_sms():
            process_inbound_sms(self.users["karim"].phone, f"{settings.SMS_KEYWORD} DUE")

        self.tl.at(self.at_time(self.day(1), 19), remind_habib)
        self.tl.at(self.at_time(self.day(1), 20), karim_due_sms)

    def bigha_block(self) -> None:
        """docs/BIGHA_MODE.md Step 5: Rahim's per-bigha pump; Salma's 2-bigha plot with a season agreement,
        installment 1 accepted and part paid, and two finished turns with pauses (run record)."""
        from apps.billing.models import Bill
        from apps.billing.services import accept_bill, record_payment
        from apps.pumps.services import create_plot, create_pump

        def _create():
            self.bigha_pump = create_pump(self.users["owner"], {
                "name": BIGHA_PUMP_NAME, "village": "Sherpur", "upazila": "Sherpur", "district": "Bogura",
                "power_source": "electric", "hourly_rate": 100, "billing_mode": "per_bigha",
                "bigha_rate": BIGHA_RATE, "installments": BIGHA_INSTALLMENTS, "slot_minutes": 120,
                "open_time": time(6, 0), "close_time": time(18, 0),
                "season_start": self.pump.season_start, "season_end": self.pump.season_end,
            })
            name, area = SALMA_BORO_PLOT
            self.plots["salma_boro"] = create_plot(self.users["salma"], {
                "name": name, "area_decimal": area, "pump": self.bigha_pump, "is_default": False})
        self.tl.at(self.at_time(self.day(12), 9, 30), _create)

        for key, days_ago, slot, events in BIGHA_TURNS:
            self.turn(key, self.day(days_ago), slot, "salma_boro", events, [], bigha=True)

        first_confirm = self.at_time(self.day(BIGHA_TURNS[0][1]) - timedelta(days=1), 19, BIGHA_TURNS[0][2] * 5)

        def _accept_first():
            bill = Bill.objects.get(agreement__plot=self.plots["salma_boro"], installment_no=1)
            accept_bill(bill, self.users["salma"])

        def _part_pay():
            record_payment(self.users["owner"], self.bigha_pump, self.users["salma"], SALMA_BORO_PAID, "bkash",
                           bkash_trx_id="5S2B8R4KTW", note="প্রথম কিস্তির অংশ")
        self.tl.at(first_confirm + timedelta(hours=1), _accept_first)
        self.tl.at(self.at_time(self.day(6), 18, 30), _part_pay)

    def today_block(self) -> None:
        """Karim's completed power-cut turn (৳150 pending), his confirmed upcoming slot, Salma's request."""
        from apps.bookings.services import create_booking

        power_cut_day = self.today
        if self.now < self.at_time(self.today, TODAY_TURN_DONE.hour, TODAY_TURN_DONE.minute):
            power_cut_day = self.day(1)
            self.notes.append(EARLY_MORNING_NOTE)
        self.turn("today", power_cut_day, 1, "karim_north", KARIM_POWER_CUT, [])

        # Karim's confirmed turn: the current or next slot with >= 30 min left, so the owner can start it live
        # (a turn can start from 30 min before its slot). Booked and confirmed yesterday evening.
        tomorrow = self.today + timedelta(days=1)
        karim_slots = [s for s in range(2, 7)
                       if self.slot_start(self.today, s) + timedelta(minutes=90) > self.now]
        if karim_slots:
            karim_day, karim_slot = self.today, karim_slots[0]
            created, confirmed = self.at_time(self.day(1), 20), self.at_time(self.day(1), 20, 20)
        else:
            karim_day, karim_slot = tomorrow, 2
            created, confirmed = self.now - timedelta(minutes=40), self.now - timedelta(minutes=30)
            self.notes.append("Seeded after the last slot: Karim's confirmed turn is tomorrow at 08:00 "
                              "(re-run seed_demo --reset on the morning of the demo).")
        self.booking("upcoming", karim_day, karim_slot, "karim_south", created, confirmed)

        # Salma's request (made 15 min ago): the next free slot that has not started yet.
        later = [s for s in range(2, 7) if (self.today, s) != (karim_day, karim_slot)
                 and self.slot_start(self.today, s) > self.now]
        salma_day, salma_slot = (self.today, later[0]) if later else (tomorrow, 3)

        def salma_request():
            self.bookings["request"] = create_booking(self.users["salma"], self.pump, self.plots["salma"],
                                                      salma_day, salma_slot)
        self.tl.at(self.now - timedelta(minutes=15), salma_request)

    def finish(self) -> None:
        from apps.notifications.models import Notification

        # Older notifications count as read; the last day's stay unread for the demo.
        Notification.objects.filter(user__phone__in=DEMO_PHONES,
                                    created_at__lt=self.now - timedelta(days=1)).update(read_at=self.now)

    def build(self) -> None:
        self.setup()
        self.past()
        self.bigha_block()
        self.today_block()
        self.tl.run()
        self.finish()


def wipe() -> None:
    """Delete the demo users and everything that belongs to them. AuditLog rows are append-only and kept."""
    from apps.accounts.models import OtpRequest, User
    from apps.applink.models import SmsMessage
    from apps.billing.models import Bill, Payment, SeasonAgreement
    from apps.bookings.models import Booking, TurnEvent
    from apps.pumps.models import Plot, Pump

    users = User.objects.filter(phone__in=DEMO_PHONES)
    pumps = Pump.objects.filter(owner__in=users)
    bookings = Booking.objects.filter(Q(pump__in=pumps) | Q(farmer__in=users))
    TurnEvent.objects.filter(booking__in=bookings).delete()  # queryset delete: no per-row delete() call
    Payment.objects.filter(Q(pump__in=pumps) | Q(farmer__in=users) | Q(recorded_by__in=users)).delete()
    Bill.objects.filter(Q(booking__in=bookings) | Q(pump__in=pumps) | Q(farmer__in=users)).delete()
    bookings.delete()
    SeasonAgreement.objects.filter(Q(pump__in=pumps) | Q(farmer__in=users)).delete()  # plots are PROTECTed by it
    Plot.objects.filter(pump__in=pumps).exclude(farmer__in=users).update(pump=None)
    Plot.objects.filter(farmer__in=users).delete()
    pumps.delete()
    SmsMessage.objects.filter(phone__in=DEMO_PHONES).delete()
    OtpRequest.objects.filter(phone__in=DEMO_PHONES).delete()
    users.delete()  # notifications and subscriptions cascade


class Command(BaseCommand):
    help = "Create the PaniPala demo: Rahim Mia's pump, five farmers, 10 days of history and today's turns."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete the existing demo data first.")
        parser.add_argument("--force", action="store_true",
                            help="Allow seeding when DJANGO_DEBUG=0 and APPLINK_MODE=live.")

    def handle(self, *args, reset=False, force=False, **options):
        from django.db import transaction

        from apps.accounts.models import User

        if not settings.DEBUG and settings.APPLINK_MODE == "live" and not force:
            raise CommandError("Refusing to seed demo data with DJANGO_DEBUG=0 and APPLINK_MODE=live "
                               "(use --force if you really mean it).")
        if User.objects.filter(phone__in=DEMO_PHONES).exists() and not reset:
            raise CommandError("Demo data already exists. Run `python manage.py seed_demo --reset` to rebuild it.")

        now = timeutil.now()
        # Mock adapter only: demo numbers must never receive a real SMS.
        with override_settings(APPLINK_MODE="mock", SMS_ENABLED=True), transaction.atomic():
            if reset:
                wipe()
            seed = DemoSeed(now)
            seed.build()

        self.report(seed)

    def report(self, seed: DemoSeed) -> None:
        from apps.billing.ledger import dues_rows
        from apps.billing.models import Bill
        from apps.bookings.models import Booking

        out = self.stdout.write
        out(self.style.SUCCESS("PaniPala demo ready."))
        out(f"  Admin  : {ADMIN_PHONE[2:]}  password = DEMO_ADMIN_PASSWORD from .env (/admin-login)")
        out(f"  Owner  : {OWNER[0][2:]}  {OWNER[1]}  (OTP 123456 in mock mode)")
        for phone, name in FARMERS.values():
            out(f"  Farmer : {phone[2:]}  {name}")
        bills = Bill.objects.filter(pump=seed.pump)
        counts = {s: bills.filter(status=s).count() for s, _ in Bill.Status.choices}
        out("  Bills  : " + ", ".join(f"{s} {n}" for s, n in counts.items()))
        from apps.billing.models import SeasonAgreement

        for a in SeasonAgreement.objects.filter(pump=seed.bigha_pump).select_related("farmer", "plot"):
            out(f"  Season : {seed.bigha_pump.name} — {a.farmer.name}, {a.plot.name} {a.area_decimal} dec "
                f"x ৳{a.bigha_rate}/bigha = ৳{a.total_taka} ({a.installments} installments)")
        today = Booking.objects.filter(pump=seed.pump, date__gte=seed.today).order_by("date", "slot_no")  # hourly pump
        for b in today:
            out(f"  {b.date} slot {b.slot_no} {timezone.localtime(b.slot_start):%H:%M}: "
                f"{b.farmer.name} ({b.status}) code {b.code}")
        for row in dues_rows(seed.users["owner"]):
            out(f"  Due    : {row['farmer']['name']} ৳{row['balance_taka']}")
        for note in seed.notes:
            out(self.style.WARNING("  Note   : " + note))
        if settings.DEMO_ADMIN_PASSWORD == "change-me":
            out(self.style.WARNING("  Note   : DEMO_ADMIN_PASSWORD is still 'change-me'. Set it in backend/.env "
                                   "before a public demo, then run seed_demo --reset."))
