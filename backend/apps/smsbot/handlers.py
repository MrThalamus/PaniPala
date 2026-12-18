"""SMS command handlers (MASTER_PROMPT section 9).

`handle_inbound(phone, text)` returns the reply text. Every action goes through the same services as the
API with source="sms". Unknown or malformed text gets a short help reply and never changes anything.
"""

from __future__ import annotations

import logging
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import timezone

from apps.billing import ledger
from apps.billing import services as billing
from apps.billing.models import Bill
from apps.bookings import services as bookings
from apps.bookings.live import queue_position
from apps.bookings.models import Booking
from apps.core import timeutil
from apps.core.exceptions import DomainError
from apps.notifications.templates import reply
from apps.pumps.models import Plot
from apps.pumps.slots import slots_for

from .parser import FARMER_COMMANDS, OWNER_COMMANDS, Command, ParseError, parse

log = logging.getLogger(__name__)
SOURCE = "sms"
WINDOW_DAYS = 14
UPCOMING = ("requested", "confirmed", "running", "paused")


class Reply(Exception):
    """Stop handling and answer with SMS_REPLIES[key]."""

    def __init__(self, key: str, **params):
        super().__init__(key)
        self.key = key
        self.params = params


def _lang(user) -> str:
    if settings.SMS_FORCE_ENGLISH:
        return "en"
    return getattr(user, "language", None) or "bn"


def _hhmm(dt) -> str:
    return timezone.localtime(dt).strftime("%H:%M")


def _short(hhmm: str) -> str:
    """'06:00' -> '06', '07:30' -> '07:30' (short slot labels)."""
    return hhmm[:2] if hhmm.endswith(":00") else hhmm


def _help(user) -> str:
    return {"farmer": "help_farmer", "owner": "help_owner"}.get(user.role, "help_admin")


def _domain_reply(err: DomainError) -> Reply:
    if err.code == "validation_error":
        fields = err.fields or {}
        if "date" in fields:
            return Reply("err_out_of_season" if "out_of_season" in fields["date"] else "err_invalid_day")
        if "slot_no" in fields:
            return Reply("err_bad_slot")
        return Reply("err_generic")
    return Reply(f"err_{err.code}")


# --- farmer -------------------------------------------------------------------------------------------

def _date_for_day(day: int):
    today = timeutil.today()
    for i in range(WINDOW_DAYS + 1):
        d = today + timedelta(days=i)
        if d.day == day:
            return d
    raise Reply("err_invalid_day")


def _default_plot(farmer) -> Plot:
    plot = Plot.objects.filter(farmer=farmer).order_by("-is_default", "id").select_related("pump").first()
    if plot is None:
        raise Reply("err_no_plot")
    return plot


def _plot_by_number(farmer, number: int | None) -> Plot:
    if number is None:
        return _default_plot(farmer)
    plots = list(Plot.objects.filter(farmer=farmer).order_by("id").select_related("pump"))
    if not 1 <= number <= len(plots):
        raise Reply("err_no_plot")
    return plots[number - 1]


def _slot(user, cmd):
    plot = _default_plot(user)
    if plot.pump is None:
        raise Reply("err_no_pump")
    d = _date_for_day(cmd.args["day"])
    free = [s for s in slots_for(plot.pump, d, user) if s["state"] == "free"]
    if not free:
        return Reply("no_free_slot", date=d)
    listing = " ".join(f"{s['slot_no']}) {_short(s['start'])}-{_short(s['end'])}" for s in free)
    return Reply("slots", date=d, slots=listing)


def _book(user, cmd):
    plot = _plot_by_number(user, cmd.args["plot"])
    if plot.pump is None:
        raise Reply("err_no_pump")
    d = _date_for_day(cmd.args["day"])
    b = bookings.create_booking(user, plot.pump, plot, d, cmd.args["slot"], source=SOURCE)
    return Reply("booked", code=b.code, date=b.date, start=_hhmm(b.slot_start), end=_hhmm(b.slot_end))


def _cancel(user, cmd):
    b = Booking.objects.select_related("pump__owner", "farmer").filter(code=cmd.args["code"], farmer=user).first()
    if b is None:
        raise Reply("err_booking_not_found")
    b = bookings.cancel_booking(b, user, source=SOURCE)
    return Reply("cancelled", code=b.code)


def _status(user, cmd):
    mine = Booking.objects.filter(farmer=user)
    b = (mine.filter(status__in=("running", "paused")).order_by("slot_start").first()
         or mine.filter(status__in=UPCOMING, slot_end__gt=timeutil.now()).order_by("slot_start").first())
    if b is None:
        return Reply("status_none")
    return Reply("status", date=b.date, start=_hhmm(b.slot_start), end=_hhmm(b.slot_end), code=b.code,
                 status=b.status, queue=queue_position(b))


def _bill(user, code) -> Bill:
    bill = Bill.objects.select_related("booking", "agreement", "pump__owner", "farmer").filter(code=code).first()
    if bill is None:
        raise Reply("err_bill_not_found")
    if bill.farmer_id != user.pk:
        raise Reply("err_not_your_bill")
    return bill


def _ok(user, cmd):
    bill = billing.accept_bill(_bill(user, cmd.args["code"]), user, source=SOURCE)
    return Reply("bill_accepted", code=bill.code, amount=bill.amount_taka)


def _no(user, cmd):
    bill = _bill(user, cmd.args["code"])
    if bill.kind == "season":  # R17: the number is the claimed plot size in decimal (শতাংশ)
        area = cmd.args["minutes"]
        if bill.status == "pending" and not 1 <= area < bill.agreement.area_decimal:
            raise Reply("err_bad_area", area=bill.agreement.area_decimal)
        bill = billing.dispute_bill(bill, user, None, "SMS", source=SOURCE, claimed_area_decimal=area)
        return Reply("bill_disputed_season", code=bill.code, area=area)
    minutes = cmd.args["minutes"]
    if bill.status == "pending" and not 0 <= minutes < bill.billed_minutes:
        raise Reply("err_bad_minutes", billed=bill.billed_minutes)
    bill = billing.dispute_bill(bill, user, minutes, "SMS", source=SOURCE)
    return Reply("bill_disputed", code=bill.code, minutes=minutes)


def _due(user, cmd):
    rows, _, _, _ = ledger.compute(Q(farmer=user), Q(farmer=user))
    owing = [r for r in rows if r["balance_taka"] > 0]
    if not owing:
        return Reply("due_none")
    tk = "৳" if _lang(user) == "bn" else " Tk"
    return Reply("due", lines="; ".join(f"{r['pump']['name']}: {r['balance_taka']}{tk}" for r in owing))


# --- owner ---------------------------------------------------------------------------------------------

def _list(user, cmd):
    today = Booking.objects.select_related("farmer").filter(
        pump__owner=user, date=timeutil.today(), status__in=("confirmed", "running", "paused")).order_by("slot_start")
    if not today:
        return Reply("list_none")
    lines = "; ".join(f"{_short(_hhmm(b.slot_start))}-{_short(_hhmm(b.slot_end))} {b.code} {b.farmer.name}" for b in today)
    return Reply("list", lines=lines)


def _start(user, cmd):
    b = Booking.objects.select_related("pump", "farmer").filter(code=cmd.args["code"], pump__owner=user).first()
    if b is None:
        raise Reply("err_booking_not_found")
    b, _ = bookings.turn_event(b, user, "start", source=SOURCE)
    return Reply("started", farmer=b.farmer.name, time=_hhmm(b.started_at))


def _only_active_turn(owner) -> Booking:
    active = list(Booking.objects.select_related("pump", "farmer")
                  .filter(pump__owner=owner, status__in=("running", "paused")).order_by("slot_start")[:2])
    if not active:
        raise Reply("err_no_running_turn")
    if len(active) > 1:
        raise Reply("use_app")
    return active[0]


def _pause(user, cmd):
    b = _only_active_turn(user)
    bookings.turn_event(b, user, "pause", reason=cmd.args["reason"], source=SOURCE)
    return Reply("paused", pause_reason=cmd.args["reason"])


def _resume(user, cmd):
    bookings.turn_event(_only_active_turn(user), user, "resume", source=SOURCE)
    return Reply("resumed")


def _stop(user, cmd):
    b, _ = bookings.turn_event(_only_active_turn(user), user, "stop", source=SOURCE)
    if b.billing_mode == "per_bigha":
        return Reply("stopped_season", minutes=(b.run_seconds or 0) // 60)
    bill = b.bill
    return Reply("stopped", code=bill.code, minutes=bill.billed_minutes, amount=bill.amount_taka)


HANDLERS = {
    "SLOT": _slot, "BOOK": _book, "CANCEL": _cancel, "STATUS": _status, "OK": _ok, "NO": _no, "DUE": _due,
    "LIST": _list, "START": _start, "PAUSE": _pause, "RESUME": _resume, "STOP": _stop,
}


def run(user, cmd: Command) -> Reply:
    if cmd.name == "HELP":
        return Reply(_help(user))
    if (cmd.name in FARMER_COMMANDS and user.role != "farmer") or (cmd.name in OWNER_COMMANDS and user.role != "owner"):
        return Reply("wrong_role")
    try:
        return HANDLERS[cmd.name](user, cmd)
    except Reply as r:
        return r
    except DomainError as err:
        return _domain_reply(err)


def handle_inbound(phone: str, text: str) -> str:
    """Reply text for one incoming SMS from `phone` (8801XXXXXXXXX)."""
    user = get_user_model().objects.filter(phone=phone, is_active=True).first()
    if user is None:
        lang = "en" if settings.SMS_FORCE_ENGLISH else "bn"
        return reply("not_registered", lang, url=settings.FRONTEND_URL)
    lang = _lang(user)
    parsed = parse(text, settings.SMS_KEYWORD, settings.SMS_KEYWORD_REQUIRED)
    if isinstance(parsed, ParseError):
        return reply(_help(user), lang)
    try:
        r = run(user, parsed)
    except Exception:  # never leave an SMS unanswered
        log.exception("SMS command failed: %r from %s", text, phone)
        r = Reply("err_generic")
    return reply(r.key, lang, **r.params)
