"""SMS templates (MASTER_PROMPT 6.7). Bangla + English, short (<= 2 Unicode segments).

Use ASCII digits and codes so people can reply. Dates as "12 Dec" (English month even in Bangla), times HH:MM.
Templates for later kinds are added in the phase that introduces them.
"""

from datetime import date, datetime

from django.utils import timezone

SMS_TEMPLATES: dict[str, dict[str, str]] = {
    "booking_confirmed": {
        "bn": "PaniPala: {date} {start}-{end} পালা নিশ্চিত। দর {rate}৳/ঘণ্টা। বুকিং {booking_code}",
        "en": "PaniPala: {date} {start}-{end} turn confirmed. Rate Tk{rate}/h. Booking {booking_code}",
    },
    "booking_removed": {
        "bn": "PaniPala: {date} স্লট {slot} বাতিল করেছেন মালিক। কারণ: {reason}",
        "en": "PaniPala: The owner cancelled your {date} slot {slot}. Reason: {reason}",
    },
    "turn_next": {
        "bn": "PaniPala: আপনার পালা {start}-এ, পাম্প {pump}। বুকিং {booking_code}",
        "en": "PaniPala: Your turn is at {start}, pump {pump}. Booking {booking_code}",
    },
    "turn_shifted": {
        "bn": "PaniPala: বিরতির কারণে আপনার পালা আনুমানিক {start}-এ শুরু হবে।",
        "en": "PaniPala: Because of a pause, your turn will start at about {start}.",
    },
    "turn_no_show": {
        "bn": "PaniPala: {date} {start}-এর পালায় আপনি আসেননি, স্লট বাতিল। কোনো বিল নেই।",
        "en": "PaniPala: You did not come for your {date} {start} turn. Slot cancelled, no bill.",
    },
    "bill_issued": {
        "bn": "PaniPala বিল {code}: {minutes} মিনিট x {rate}৳/ঘণ্টা = {amount}৳ (বিরতি {paused} মি. বাদ)। "
              "মানলে: PANI OK {code} । আপত্তি: PANI NO {code} <মিনিট>",
        "en": "PaniPala bill {code}: {minutes} min x Tk{rate}/h = Tk{amount} (paused {paused} min not billed). "
              "Reply PANI OK {code} or PANI NO {code} <minutes>",
    },
    "bill_reminder": {
        "bn": "PaniPala: বিল {code} ({amount}৳) এখনো মানেননি। ৭২ ঘণ্টা পর স্বয়ংক্রিয়ভাবে গৃহীত হবে।",
        "en": "PaniPala: Bill {code} (Tk{amount}) is not answered yet. It will be auto-accepted after 72 hours.",
    },
    "overrun_alert": {
        "bn": "PaniPala: {farmer}-এর পালা নির্ধারিত সময়ের {minutes} মিনিট বেশি চলছে। থামাতে ভুলবেন না।",
        "en": "PaniPala: {farmer}'s turn is running {minutes} min past its time. Don't forget to stop it.",
    },
    "bill_disputed": {
        "bn": "PaniPala: {farmer} বিল {code}-এ আপত্তি দিয়েছেন: {claimed} মিনিট। অ্যাপে দেখুন।",
        "en": "PaniPala: {farmer} disputed bill {code}: claims {claimed} min. Please check the app.",
    },
    "bill_resolved": {
        "bn": "PaniPala: বিল {code} এখন {minutes} মিনিট = {amount}৳ ({result})।",
        "en": "PaniPala: Bill {code} is now {minutes} min = Tk{amount} ({result}).",
    },
    "payment_recorded": {
        "bn": "PaniPala: {amount}৳ ({method}) জমা হয়েছে। বাকি {balance}৳।",
        "en": "PaniPala: Tk{amount} ({method}) received. Balance Tk{balance}.",
    },
    "dues_reminder": {
        "bn": "PaniPala: {pump} পাম্পে আপনার বাকি {balance}৳। দয়া করে পরিশোধ করুন।",
        "en": "PaniPala: You owe Tk{balance} at {pump}. Please pay.",
    },
}

# Words substituted into templates per language.
WORDS = {
    "result": {
        "bn": {"adjusted": "সংশোধিত", "kept": "বহাল"},
        "en": {"adjusted": "adjusted", "kept": "kept"},
    },
    "method": {
        "bn": {"cash": "নগদ", "bkash": "bKash"},
        "en": {"cash": "cash", "bkash": "bKash"},
    },
}

REASON_MAX = 60  # keep removal SMS within 2 segments


def sms_date(d) -> str:
    """date/datetime/ISO string -> '12 Dec'."""
    if isinstance(d, str):
        d = date.fromisoformat(d[:10])
    if isinstance(d, datetime):
        d = timezone.localtime(d).date()
    return f"{d.day} {d.strftime('%b')}"


def render(kind: str, lang: str, params: dict) -> str | None:
    """SMS text for `kind` in `lang` ('bn'/'en'), or None if the kind has no SMS template."""
    templates = SMS_TEMPLATES.get(kind)
    if not templates:
        return None
    values = dict(params)
    if "date" in values:
        values["date"] = sms_date(values["date"])
    if "reason" in values:
        values["reason"] = str(values["reason"])[:REASON_MAX]
    for key, words in WORDS.items():
        if key in values:
            values[key] = words.get(lang, words["en"]).get(str(values[key]), values[key])
    return templates.get(lang, templates["en"]).format(**values)
