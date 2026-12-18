# PaniPala SMS commands

> Copied from docs/MASTER_PROMPT.md section 9 (Phase 0).

## 9. SMS commands (`smsbot/`)

Normalization: trim, collapse spaces, uppercase, Bangla digits → ASCII. If `SMS_KEYWORD_REQUIRED=1` the first token must be `SMS_KEYWORD` (`PANI`); otherwise a missing keyword is tolerated (`TODO(applink)`: whether Applink strips the keyword). Sender must be an active registered user, else reply `not_registered` ("Register in the PaniPala app: {FRONTEND_URL}"). Unknown/malformed → short help reply, never an action. Every action goes through the same services as the API with `source="sms"`. Replies are in the user's language, ≤ 2 segments.

| Role | Command | Behaviour |
|---|---|---|
| any | `PANI HELP` | role-specific command list |
| farmer | `PANI SLOT <day>` | `<day>` 1–31 → the first date in `[today, today+14]` with that day-of-month; pump = default plot's pump. Reply `12 Dec: 1) 06-08 3) 10-12` or "no free slot". |
| farmer | `PANI BOOK <day> <slot> [plotNo]` | create booking (`source=sms`); reply with booking code and "waiting for owner". |
| farmer | `PANI CANCEL <bookingCode>` | cancel (2 h rule) |
| farmer | `PANI STATUS` | next booking: date, slot time, status, queue position |
| farmer | `PANI OK <billCode>` | accept bill |
| farmer | `PANI NO <billCode> <minutes>` | dispute with `reason="SMS"`. For a per-bigha season bill the number is the claimed plot size in decimal (শতাংশ), 1 ≤ n < agreed area (docs/BIGHA_MODE.md R17). |
| farmer | `PANI DUE` | balance per pump `Pump: 400 Tk` |
| owner | `PANI LIST` | today's confirmed/running bookings: `06-08 K4P1 Karim` |
| owner | `PANI START <bookingCode>` | start |
| owner | `PANI PAUSE [CUT\|FAULT\|FARMER\|OTHER]` | pause the owner's only running turn; default `power_cut`. If the owner has more than one running/paused turn → reply "use the app". |
| owner | `PANI RESUME` / `PANI STOP` | same targeting rule; STOP replies with bill code and amount (per-bigha turn: `Stopped. Ran {minutes} min. Season plan, no bill.`) |

Errors map `DomainError.code` to short messages (e.g. `slot_taken`, `too_late_to_cancel`, `bill_not_found`, `not_your_bill`, `invalid_transition`).


## Implementation notes (Phase 9)

- Code: `backend/apps/smsbot/parser.py` (pure parser) and `handlers.py` (`handle_inbound(phone, text) -> reply`). Wired into `POST /api/applink/sms/receive/` and `POST /api/dev/sms/inbound/`. Reply texts (bn + en) live in `backend/apps/notifications/templates.py` (`SMS_REPLIES`).
- Normalization: spaces collapsed, uppercase, Bangla digits ০-৯ → 0-9 (`PANI SLOT ৬` = `PANI SLOT 6`). `PANI` alone = `PANI HELP`.
- Replies use the sender's language (`SMS_FORCE_ENGLISH=1` → English), ASCII digits and codes, and are cut to 2 segments (134 characters with Bangla, 306 ASCII-only).
- Unknown command, missing keyword or wrong arguments → the role's help text; nothing changes. A command for the other role → "not for your account". Unregistered or deactivated sender → "Register in the PaniPala app: {FRONTEND_URL}".
- `SLOT`/`BOOK` day: the first date in today..today+14 with that day of month; otherwise "not within the next 14 days". `SLOT` uses the default plot's pump; `BOOK ... [plotNo]` uses that plot's pump (plot numbers = order of creation).
- `NO <bill> <minutes>` disputes with reason `SMS`; minutes must be less than the billed minutes.
- `PAUSE/RESUME/STOP` act on the owner's only running/paused turn; none → "no turn is running", more than one → "use the app".
- Slot labels are short: `06-08`, or `07:30-09:00` for 90-minute slots.

### Examples (mock mode, `/dev/sms` → "Simulate incoming SMS")

| From | Send | Reply (bn) |
|---|---|---|
| farmer | `PANI SLOT 6` | `PaniPala 6 Feb: 1) 06-08 3) 10-12 …` |
| farmer | `PANI BOOK 6 4` | `PaniPala: বুকিং K4P1 - 6 Feb 12:00-14:00। মালিকের নিশ্চিত করার অপেক্ষায়।` |
| farmer | `PANI OK AB23` | `PaniPala: বিল AB23 (150৳) মেনে নেওয়া হয়েছে। ধন্যবাদ।` |
| farmer | `PANI NO AB23 80` | `PaniPala: বিল AB23-এ আপনার আপত্তি (80 মিনিট) মালিকের কাছে গেছে।` |
| farmer | `PANI DUE` | `PaniPala বাকি: রহিম মিয়ার পাম্প: 150৳` |
| owner | `PANI LIST` | `PaniPala আজ: 06-08 K4P1 Karim` |
| owner | `PANI START K4P1` | `PaniPala: Karim-এর পালা চালু (06:02)।` |
| owner | `PANI PAUSE CUT` | `PaniPala: পালা বিরতিতে (বিদ্যুৎ নেই)।` |
| owner | `PANI STOP` | `PaniPala: পালা বন্ধ। বিল AB23: 90 মিনিট = 150৳।` |

`TODO(applink)`: whether Applink strips the keyword before forwarding (then set `SMS_KEYWORD_REQUIRED=0`).
