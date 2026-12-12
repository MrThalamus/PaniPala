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
| farmer | `PANI NO <billCode> <minutes>` | dispute with `reason="SMS"` |
| farmer | `PANI DUE` | balance per pump `Pump: 400 Tk` |
| owner | `PANI LIST` | today's confirmed/running bookings: `06-08 K4P1 Karim` |
| owner | `PANI START <bookingCode>` | start |
| owner | `PANI PAUSE [CUT\|FAULT\|FARMER\|OTHER]` | pause the owner's only running turn; default `power_cut`. If the owner has more than one running/paused turn → reply "use the app". |
| owner | `PANI RESUME` / `PANI STOP` | same targeting rule; STOP replies with bill code and amount |

Errors map `DomainError.code` to short messages (e.g. `slot_taken`, `too_late_to_cancel`, `bill_not_found`, `not_your_bill`, `invalid_transition`).

