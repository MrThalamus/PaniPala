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
    # Per-bigha season mode (docs/BIGHA_MODE.md 4.3). render() picks "<kind>_season" when params["mode"] is
    # "season".
    "booking_confirmed_season": {
        "bn": "PaniPala: {date} {start}-{end} পালা নিশ্চিত। বিঘা চুক্তি {area} শতাংশ x {rate}৳ = {total}৳ (সিজন)। "
              "বুকিং {booking_code}",
        "en": "PaniPala: {date} {start}-{end} turn confirmed. Season plan {area} dec x Tk{rate}/bigha = Tk{total}. "
              "Booking {booking_code}",
    },
    "bill_issued_season": {
        "bn": "PaniPala বিল {code}: {area} শতাংশ x {rate}৳/বিঘা = {total}৳, কিস্তি {k}/{n}: {amount}৳। "
              "মানলে: PANI OK {code} । আপত্তি: PANI NO {code} <শতাংশ>",
        "en": "PaniPala bill {code}: {area} dec x Tk{rate}/bigha = Tk{total}, part {k}/{n}: Tk{amount}. "
              "Reply PANI OK {code} or PANI NO {code} <decimals>",
    },
    "bill_disputed_season": {
        "bn": "PaniPala: {farmer} বিল {code}-এ আপত্তি দিয়েছেন: জমি {claimed} শতাংশ। অ্যাপে দেখুন।",
        "en": "PaniPala: {farmer} disputed bill {code}: claims {claimed} dec of land. Please check the app.",
    },
    "bill_resolved_season": {
        "bn": "PaniPala: বিল {code} এখন {area} শতাংশ = {amount}৳ ({result})।",
        "en": "PaniPala: bill {code} is now {area} dec = Tk{amount} ({result}).",
    },
    "turn_recorded": {
        "bn": "PaniPala: পালা {booking_code} শেষ। পানি চলেছে {minutes} মি., বিরতি {paused} মি.। বিঘা চুক্তি, আলাদা বিল নেই।",
        "en": "PaniPala: turn {booking_code} done. Water ran {minutes} min, paused {paused} min. Season plan, "
              "no separate bill.",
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
    "status": {
        "bn": {"requested": "অনুরোধ", "confirmed": "নিশ্চিত", "running": "চলছে", "paused": "বিরতি"},
        "en": {"requested": "requested", "confirmed": "confirmed", "running": "running", "paused": "paused"},
    },
    "pause_reason": {
        "bn": {"power_cut": "বিদ্যুৎ নেই", "pump_fault": "পাম্প নষ্ট", "farmer_request": "কৃষকের অনুরোধ",
               "other": "অন্যান্য"},
        "en": {"power_cut": "power cut", "pump_fault": "pump fault", "farmer_request": "farmer request",
               "other": "other"},
    },
}

# Replies to SMS commands (MASTER_PROMPT section 9). Codes and commands stay in ASCII so people can reply.
SMS_REPLIES: dict[str, dict[str, str]] = {
    "help_farmer": {
        "bn": "PaniPala: PANI SLOT <তারিখ> | BOOK <তারিখ> <স্লট> [জমি] | CANCEL <কোড> | STATUS | OK <বিল> | "
              "NO <বিল> <মিনিট/শতাংশ> | DUE",
        "en": "PaniPala: PANI SLOT <day> | BOOK <day> <slot> [plot] | CANCEL <code> | STATUS | OK <bill> | "
              "NO <bill> <min, or decimals for season bills> | DUE",
    },
    "help_owner": {
        "bn": "PaniPala: PANI LIST | START <কোড> | PAUSE [CUT/FAULT/FARMER/OTHER] | RESUME | STOP",
        "en": "PaniPala: PANI LIST | START <code> | PAUSE [CUT/FAULT/FARMER/OTHER] | RESUME | STOP",
    },
    "help_admin": {
        "bn": "PaniPala: SMS কমান্ড কৃষক ও পাম্প মালিকদের জন্য।",
        "en": "PaniPala: SMS commands are for farmers and pump owners.",
    },
    "not_registered": {
        "bn": "PaniPala অ্যাপে নিবন্ধন করুন: {url}",
        "en": "Register in the PaniPala app: {url}",
    },
    "wrong_role": {
        "bn": "PaniPala: এই কমান্ড আপনার জন্য নয়। PANI HELP পাঠান।",
        "en": "PaniPala: This command is not for your account. Send PANI HELP.",
    },
    "slots": {"bn": "PaniPala {date}: {slots}", "en": "PaniPala {date}: {slots}"},
    "no_free_slot": {"bn": "PaniPala: {date}-এ খালি স্লট নেই।", "en": "PaniPala: No free slot on {date}."},
    "booked": {
        "bn": "PaniPala: বুকিং {code} - {date} {start}-{end}। মালিকের নিশ্চিত করার অপেক্ষায়।",
        "en": "PaniPala: Booking {code} - {date} {start}-{end}. Waiting for the owner to confirm.",
    },
    "cancelled": {"bn": "PaniPala: বুকিং {code} বাতিল হয়েছে।", "en": "PaniPala: Booking {code} cancelled."},
    "status": {
        "bn": "PaniPala: {date} {start}-{end} {code} - {status}। আপনার আগে {queue} জন।",
        "en": "PaniPala: {date} {start}-{end} {code} - {status}. {queue} ahead of you.",
    },
    "status_none": {"bn": "PaniPala: কোনো আসন্ন পালা নেই।", "en": "PaniPala: No upcoming turn."},
    "bill_accepted": {
        "bn": "PaniPala: বিল {code} ({amount}৳) মেনে নেওয়া হয়েছে। ধন্যবাদ।",
        "en": "PaniPala: Bill {code} (Tk{amount}) accepted. Thank you.",
    },
    "bill_disputed": {
        "bn": "PaniPala: বিল {code}-এ আপনার আপত্তি ({minutes} মিনিট) মালিকের কাছে গেছে।",
        "en": "PaniPala: Your dispute on bill {code} ({minutes} min) was sent to the owner.",
    },
    "due": {"bn": "PaniPala বাকি: {lines}", "en": "PaniPala dues: {lines}"},
    "due_none": {"bn": "PaniPala: আপনার কোনো বাকি নেই।", "en": "PaniPala: You owe nothing."},
    "list": {"bn": "PaniPala আজ: {lines}", "en": "PaniPala today: {lines}"},
    "list_none": {"bn": "PaniPala: আজ কোনো নিশ্চিত পালা নেই।", "en": "PaniPala: No confirmed turns today."},
    "started": {"bn": "PaniPala: {farmer}-এর পালা চালু ({time})।", "en": "PaniPala: {farmer}'s turn started ({time})."},
    "paused": {"bn": "PaniPala: পালা বিরতিতে ({pause_reason})।", "en": "PaniPala: Turn paused ({pause_reason})."},
    "resumed": {"bn": "PaniPala: পালা আবার চালু।", "en": "PaniPala: Turn resumed."},
    "stopped": {
        "bn": "PaniPala: পালা বন্ধ। বিল {code}: {minutes} মিনিট = {amount}৳।",
        "en": "PaniPala: Turn stopped. Bill {code}: {minutes} min = Tk{amount}.",
    },
    "stopped_season": {
        "bn": "PaniPala: পালা বন্ধ। পানি চলেছে {minutes} মিনিট। বিঘা চুক্তি, আলাদা বিল নেই।",
        "en": "PaniPala: Stopped. Ran {minutes} min. Season plan, no bill.",
    },
    "bill_disputed_season": {
        "bn": "PaniPala: বিল {code}-এ আপনার আপত্তি (জমি {area} শতাংশ) মালিকের কাছে গেছে।",
        "en": "PaniPala: Your dispute on bill {code} ({area} dec) was sent to the owner.",
    },
    "use_app": {
        "bn": "PaniPala: একাধিক পালা চলছে, অ্যাপ ব্যবহার করুন।",
        "en": "PaniPala: More than one turn is running. Please use the app.",
    },
    # errors (DomainError codes and command problems)
    "err_slot_taken": {"bn": "PaniPala: স্লটটি আগেই বুক হয়েছে। PANI SLOT দিয়ে খালি স্লট দেখুন।",
                       "en": "PaniPala: That slot is taken. Send PANI SLOT to see free slots."},
    "err_too_late_to_cancel": {"bn": "PaniPala: স্লট শুরুর ২ ঘণ্টার কম বাকি, বাতিল করা যাবে না।",
                               "en": "PaniPala: Less than 2 hours to the slot, it cannot be cancelled."},
    "err_booking_not_found": {"bn": "PaniPala: এই কোডে আপনার কোনো বুকিং নেই।",
                              "en": "PaniPala: No booking of yours has this code."},
    "err_bill_not_found": {"bn": "PaniPala: এই কোডে কোনো বিল নেই।", "en": "PaniPala: No bill has this code."},
    "err_not_your_bill": {"bn": "PaniPala: এই বিলটি আপনার নয়।", "en": "PaniPala: This bill is not yours."},
    "err_invalid_transition": {"bn": "PaniPala: এই অবস্থায় কাজটি করা যায় না।",
                               "en": "PaniPala: This cannot be done right now."},
    "err_plan_inactive": {"bn": "PaniPala: মালিকের প্ল্যান বন্ধ, এখন বুকিং বা পালা চালু করা যাবে না।",
                          "en": "PaniPala: The owner's plan is paused; bookings and turns cannot start."},
    "err_pump_busy": {"bn": "PaniPala: এই পাম্পে আরেকটি পালা চলছে।",
                      "en": "PaniPala: Another turn is running on this pump."},
    "err_too_early_to_start": {"bn": "PaniPala: স্লট শুরুর ৩০ মিনিট আগে থেকে চালু করা যায়।",
                               "en": "PaniPala: A turn can start at most 30 min before its slot."},
    "err_no_running_turn": {"bn": "PaniPala: এখন কোনো পালা চলছে না।", "en": "PaniPala: No turn is running now."},
    "err_no_plot": {"bn": "PaniPala: এই নম্বরে আপনার জমি নেই। অ্যাপে জমি যোগ করুন।",
                    "en": "PaniPala: No plot with this number. Add plots in the app."},
    "err_no_pump": {"bn": "PaniPala: আপনার জমির সাথে কোনো পাম্প যুক্ত নেই। অ্যাপে পাম্প বাছুন।",
                    "en": "PaniPala: Your plot has no pump. Choose one in the app."},
    "err_invalid_day": {"bn": "PaniPala: আগামী ১৪ দিনে এই তারিখ নেই।",
                        "en": "PaniPala: That day is not within the next 14 days."},
    "err_out_of_season": {"bn": "PaniPala: তারিখটি পাম্পের মৌসুমের বাইরে।",
                          "en": "PaniPala: That date is outside the pump's season."},
    "err_bad_slot": {"bn": "PaniPala: এই স্লট নেওয়া যাবে না। PANI SLOT দিয়ে দেখুন।",
                     "en": "PaniPala: That slot cannot be booked. Send PANI SLOT to check."},
    "err_bad_minutes": {"bn": "PaniPala: মিনিট বিলের {billed} মিনিটের কম হতে হবে।",
                        "en": "PaniPala: Minutes must be less than the billed {billed}."},
    "err_bad_area": {"bn": "PaniPala: জমির মাপ ১ থেকে চুক্তির {area} শতাংশের কম হতে হবে।",
                     "en": "PaniPala: The plot size must be from 1 to less than the agreed {area} dec."},
    "err_out_of_order": {"bn": "PaniPala: সময়ের ক্রম ঠিক নেই, অ্যাপ ব্যবহার করুন।",
                         "en": "PaniPala: Event time is out of order. Please use the app."},
    "err_generic": {"bn": "PaniPala: কাজটি হয়নি। PANI HELP পাঠান বা অ্যাপ ব্যবহার করুন।",
                    "en": "PaniPala: That did not work. Send PANI HELP or use the app."},
}

GSM_2_SEGMENTS = 306  # 2 x 153 (GSM-7)
UCS2_2_SEGMENTS = 134  # 2 x 67 (Unicode)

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
    if params.get("mode") == "season" and f"{kind}_season" in SMS_TEMPLATES:
        kind = f"{kind}_season"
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


def fit_two_segments(text: str) -> str:
    """Cut a reply to 2 SMS segments (shorter limit when the text needs Unicode)."""
    limit = GSM_2_SEGMENTS if all(ord(ch) < 128 for ch in text) else UCS2_2_SEGMENTS
    return text if len(text) <= limit else text[: limit - 1] + "…"


def reply(key: str, lang: str, **params) -> str:
    """Reply text for an SMS command, in `lang`, within 2 segments."""
    templates = SMS_REPLIES.get(key) or SMS_REPLIES["err_generic"]
    values = dict(params)
    if "date" in values:
        values["date"] = sms_date(values["date"])
    for word_key, words in WORDS.items():
        if word_key in values:
            values[word_key] = words.get(lang, words["en"]).get(str(values[word_key]), values[word_key])
    return fit_two_segments(templates.get(lang, templates["en"]).format(**values))
