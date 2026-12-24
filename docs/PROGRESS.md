# PaniPala — Progress

## Phase 0 — Repo setup, CLAUDE.md, skeletons (12 Dec 2026)

**Done**
- Git repo, `.gitignore`, `CLAUDE.md` (MASTER_PROMPT section 13 verbatim), README with run instructions.
- `docs/MASTER_PROMPT.md`, `docs/api.md` (section 7), `docs/applink.md` (section 8 + empty Findings), `docs/sms-commands.md` (section 9).
- `shared/billing_cases.json`: the six cases of 6.1, date 2027-02-06, `+06:00` offsets, with run/paused seconds.
- Backend: Django 5.2 project `config`, env-driven settings (all keys of 3.3), Asia/Dhaka, DRF + simplejwt defaults, CORS, WhiteNoise, `apps.core` with `GET /api/health/`. `requirements.txt` pinned from `pip freeze`. pytest + 1 health test.
- Frontend: Vite React-TS, Tailwind v4 via `@tailwindcss/vite` (no config file), React Router, TanStack Query, i18next (`bn` default, `en`), self-hosted Noto Sans Bengali, AppShell (bottom nav < md, sidebar ≥ md, top bar with language toggle), Home page calling `/api/health/`. Vitest with an i18n key-parity test.

**Assumptions / deviations**
- Python 3.12 is not installed on this machine; the venv uses **Python 3.13** (Django 5.2 supports it). The Dockerfile in Phase 14 will still use 3.12.
- Health test lives in `backend/apps/core/tests/` (the Phase 0 file list did not name a tests location).
- `config/settings.py` lists `rest_framework`, `corsheaders`, `apps.core`. `migrate` is not run (Phase 1).
- Frontend extra files: `src/pages/Home.tsx` (temporary health home, replaced by role homes in Phase 3), `src/components/layout/navItems.tsx` (shared nav list), `src/vite-env.d.ts`, `src/api/client.ts` + `types.ts` (minimal), `src/test/i18n.test.ts` (key parity, so `npm test` has a test).
- `tsconfig.app.json`: added `resolveJsonModule` (JSON imports for i18n and later `billing_cases.json`).
- Language preference stored in `localStorage` key `panipala.lang`; `<html lang>` follows it (Bangla base font 17 px).
- `pytest.ini` ignores WhiteNoise's "No directory at staticfiles" warning (folder appears after `collectstatic` in Phase 14).

**Known gaps**
- Placeholder nav links (`/book`, `/bills`, …) go to Not Found until their phases.
- `docs/PaniPala-proposal.md` not in the repo yet: Alice to add it.
- `npm install` reports 4 moderate audit advisories in dev/build dependencies; not addressed.

**How to verify**
- `cd backend && .venv\Scripts\activate && pytest -q` → 1 passed; `python manage.py runserver` → http://localhost:8000/api/health/.
- `cd frontend && npm run build && npm test -- --run`; `npm run dev` → http://localhost:5173 (Bangla shell, toggle in the top bar; resize to 375 px / 1280 px).

## Phase 1 — Data models, billing engine, state machine, Django admin (12 Dec 2026)

**Done**
- Apps `accounts, pumps, bookings, billing, notifications, applink, subscriptions` (+ `core.AuditLog`) with every model of section 4, `TextChoices`, `uniq_active_slot` constraint, initial migrations. `AUTH_USER_MODEL = "accounts.User"` (phone login; `createsuperuser` asks phone + password).
- `core/`: `phone.py` (normalize / Banglalink / tel: format), `codes.py` (4-char codes, retry until unique), `money.py` (`amount_for`), `timeutil.py` (`now`, `today`, `localdate`, `local_dt`), `exceptions.py` (`DomainError`, `validation_error`, DRF handler → `{"error": {code, message, fields}}`), `audit.py`.
- `billing/engine.py`: pure `compute_bill`, `amount_for`, `live_state` (make-up cap 3600 s, overrun, pause limit > 3600 s). Runs `shared/billing_cases.json`.
- `bookings/state.py`: `transition(booking, action, actor, *, source, ip, **data)` for the whole table of section 5, incl. 6.3 effective-time rules (device-time clamp +2 min, `out_of_order`, `clock_flag` > 12 h), `select_for_update`, AuditLog, no-op `on_transition` hook. Stop creates the Bill in the same transaction via `billing.services.create_bill_for`.
- Django admin for every model; `TurnEvent`, `AuditLog`, `ApplinkCallLog` read-only. Booking status is read-only in admin.
- 176 backend tests.

**Assumptions / deviations**
- Error codes where section 5 says only "else DomainError": wrong actor → `forbidden` (403; views will return 404 for out-of-scope objects first); bad input on create/remove/pause → `validation_error` (400) with `fields`, e.g. `{"date": ["out_of_window"|"out_of_season"]}`, `{"slot_no": ["invalid"|"past"]}`, `{"plot": ["not_yours"]}`, `{"reason": ["required"|"invalid"]}`; inactive pump and wrong status → `invalid_transition` (409). Start on a future date → `too_early_to_start`; on a past date → `invalid_transition`.
- `owner_plan_active()` lives in `subscriptions/models.py` (read helper; services come in Phase 10).
- `User` has `created_at` in addition to `date_joined`; `name` is optional (blank) so `createsuperuser` only asks phone + password. `User.save()` normalizes the phone and forces `is_staff = (role == admin)`.
- `UserManager.get_by_natural_key` normalizes the phone, so admin login accepts `01…`, `+880…` or `880…` (fix after Alice's report: login with `01…` failed).
- `Pump.slot_times(n)` and `Pump.in_season(d)` model helpers (needed to compute `slot_start/slot_end` on create). `Plot.number` is a property.
- `TurnEvent` and `AuditLog` are append-only in code (save on existing row / delete raise `RuntimeError`).
- Event timing rules of 6.3 are implemented in the state machine now (Phase 6 adds `client_uuid` duplicate handling and notifications).
- `create_bill_for` returns rate from `booking.locked_rate`; `Bill.clock_flag` = any event flagged.
- Shared pytest fixtures were added to `backend/conftest.py` (outside the Phase 1 file list).
- R5 priority flag on create is not set yet (Phase 5 per spec).

**Known gaps**
- No API endpoints, serializers, notifications or Applink calls yet (Phases 2–6).

**How to verify**
- `cd backend && .venv\Scripts\activate && pytest -q` → 176 passed.
- Fresh DB: delete `db.sqlite3`, `python manage.py migrate`, `python manage.py createsuperuser` (phone `01900000000` + a password), `runserver`, open http://localhost:8000/admin/ and log in with the phone number.

## Phase 2 — Applink module (mock + live adapters, webhooks, dev SMS inbox) (12 Dec 2026)

**Done**
- `applink/base.py` (interface, `ApplinkError`, `ApplinkUnavailable`, `mask`, `log_call`), `payloads.py` (request bodies of 8.2, shared by both adapters), `mock.py` (8.5), `live.py` (8.6), `client.get_client()`. Every call writes an `ApplinkCallLog` with the password as `***`.
- Webhooks `POST /api/applink/sms/receive|sms/report|subscription/notify/?token=` with token, IP allow-list (`X-Forwarded-For` first hop) and live-mode `applicationId` checks; every inbound call logged. `sms/receive` stores the message and replies "PaniPala: command received" (handler in Phase 9).
- `subscriptions.services.apply_notify` (stub: status, frequency, last_notified_at, masked payload, audit). Mock subscribe with `MOCK_SUBSCRIPTION_AUTO_CONFIRM=1` calls it back with `REGISTERED` (inbound call log visible in admin).
- `notifications.services.send_sms` (+ `deliver` for retries): saves `SmsMessage`; Applink failures → `status=failed`, never raised.
- Dev endpoints `dev/sms`, `dev/sms/inbound`, `dev/subscription/notify`, `dev/run-jobs` (empty `core/jobs.py` runner).
- Frontend `/dev/sms` (only when `VITE_DEV_TOOLS=1`): message list (newest first, In/Out badge, phone, name, time, body, status, delivery status, kind), 5 s auto-refresh, phone filter, simulate incoming SMS (shows reply), simulate subscription notify, run jobs. `api/endpoints.ts`, `i18n/format.ts` (`num`, `dateTime`), `error.*` / `sms.*` / `dev.*` keys in bn + en.
- 242 backend tests (66 new); live adapter tests patch `requests.post` (no network).

**Assumptions / deviations**
- The adapter's `sms_send` does not write `SmsMessage`; `send_sms` does (one row per SMS, avoids duplicates). Mock `otp_request` does write the "PaniPala OTP: 123456" SMS itself (in live mode Applink sends it).
- `otp_verify` returns `ok: false` for `E1850/E1851/E1855` (user typed a wrong/expired code) and raises `ApplinkError` for other non-S1000 codes (e.g. `E1603`). Other calls raise on any non-S1000; `sms_send` also accepts `P…` (partial) codes and reports per-number results.
- Any HTTP status ≥ 400, timeout, connection error or non-JSON body → `ApplinkUnavailable`.
- `applicationHash` uses the docs example `"abcdefgh"` until Applink gives the real value (`TODO(applink)`).
- Dev routes are always registered but return 404 unless `DEV_TOOLS_ENABLED=1` (checked per request, so tests and settings changes work without reloading URLs). Same 404 behaviour as the spec.
- Webhook errors use our error shape (403 forbidden, 400 validation_error/invalid_phone, 500 server_error); no Applink status codes are invented.
- Delivery reports match `messageId` or `requestId` against both `applink_message_id` and `applink_request_id`; unknown `deliveryStatus` values are stored as `UNKNOWN`.
- `dev/subscription/notify` returns 404 when the phone is not a pump owner.

**Known gaps / TODO(applink)**
- `applicationHash` / `applicationMetaData` for a web PWA; Bangla with `encoding "0"`; `tel:` vs `tel:+`; report matching key; pending subscription status values; whether OTP verify returns `REGISTERED`; push vs polling for `/sms/receive`.
- The `/dev/sms` page UI was build-checked, not viewed in a browser by me.

**How to verify**
- `pytest -q` → 242 passed. `npm run build`, `npm test -- --run` → 1 passed.
- Run backend + frontend, open http://localhost:5173/dev/sms. Simulate SMS from `01896229708` with `PANI HELP` → reply "PaniPala: command received"; both messages appear in the list within 5 s.
- `curl -X POST http://localhost:8000/api/applink/sms/receive/` → 403; with `?token=change-me` (value from `.env`) → `{"statusCode":"S1000",...}`. Django admin → Applink call logs shows the inbound rows, passwords as `***`.
- Set `DEV_TOOLS_ENABLED=0` in `backend/.env`, restart → `/api/dev/sms/` returns 404.

## Phase 3 — OTP auth, registration, roles (12 Dec 2026)

**Done**
- Backend `accounts/services.py`, `views.py`, `urls.py`, `serializers.py`: `auth/otp/request`, `auth/otp/verify`, `auth/register`, `auth/refresh`, `auth/admin-login`, `me` (GET/PATCH) as in 7.2. OTP valid 5 min, max 5 verify attempts, signup token 15 min, one phone = one role (409 `phone_exists`), owners get `Subscription(UNREGISTERED)`, `otp_verified_at` set on every successful verify (R12), `applink_subscription_status` stored.
- `core/throttles.py` (DB-based: 1/60 s and 5/h per phone, 20/h per IP → 429 `rate_limited` + `retry_after`), `core/permissions.py` (`IsFarmer`, `IsOwner`, `IsAdminRole`, `IsFarmerOrOwner`), `core/middleware.py` (`last_seen_at` at most every 5 min).
- JWT: access 30 min, refresh 7 days, rotation on refresh; refresh refused for inactive users.
- Frontend: `api/client.ts` (JWT header, one shared refresh on 401, logout event), `api/errors.ts` (`error.<code>` with fields), `auth/AuthContext.tsx` (session restore, language sync to `/me`), `auth/RequireRole.tsx` (+ `PublicOnly`), pages Login (Banglalink warning), Otp (6 boxes, paste, auto-submit, resend after 60 s, demo hint when `VITE_DEV_TOOLS=1`), Register (role cards, name, language), AdminLogin, Settings (name, language, server mode, logout), placeholder role homes. Role-aware AppShell: farmer/owner bottom nav with a "More" sheet, admin 5-item bottom nav, sidebar ≥ md, notification bell.
- 289 backend tests (47 new).

**Assumptions / deviations**
- `request_id` = signed OtpRequest id (opaque). Non-digit codes count as an attempt and return `otp_invalid`.
- New error codes not in the spec: `otp_request_failed` (Applink refused the OTP request), `signup_token_invalid`, `invalid_credentials` (admin login, always 401), `account_disabled` (inactive user verifies OTP, 403), `token_not_valid` (refresh).
- No refresh-token blacklist (old refresh tokens stay valid until expiry); avoids logging out a second tab that refreshes at the same moment. Can be added with `token_blacklist` later.
- Language toggle while logged in PATCHes `/me` from `AuthContext` (the toggle component itself is unchanged).
- Helper files: `auth/phone.ts`, `auth/pending.ts` (sessionStorage for the login flow), `pages/auth/AuthLayout.tsx`. The Phase 0 `pages/Home.tsx` was removed; `/` now redirects by role or to `/login`.
- Owner redirect to `/o/pumps/new` when no pump is in Phase 4 (spec). Nav links to pages of later phases show Not Found for now.
- pytest ignores PyJWT's short-key warning caused by `DJANGO_SECRET_KEY=change-me`. Use a long random key outside local dev.

**How to verify**
- `pytest -q` → 289 passed; `npm run build`; `npm test -- --run` → 1 passed.
- Use made-up numbers in mock mode (OTP `123456`): owner `01912000001` → `/o`; farmer `01912000002` → `/f`; farmer opening `/o` is sent back to `/f`. Non-Banglalink (e.g. `01712000006`) shows the warning but works. Ask for a second code within 60 s → error with seconds. 6 wrong codes → "too many". OTP SMS visible on `/dev/sms`.
- Admin: `/admin-login` with the superuser phone + password → `/admin`.

## Phase 4 — Pumps, plots, profiles (12 Dec 2026)

**Done**
- Backend `pumps/`: `slots.py` (`slots_for`: free/taken/mine/past/closed), `serializers.py` (Pump shape of 7.1 with `owner`, `slot_count`, `plan_active`; Plot with `pump_id`, `pump_name`, `number`), `services.py` (create/update pump, create/update/delete plot with audit; default-plot rule; `plot_in_use`), `views.py` + `urls.py` (`pumps`, `pumps/{id}`, `pumps/{id}/slots`, `plots`, `plots/{id}`), scoping with 404.
- Frontend: UI kit `components/ui/{Button,Card,Badge,Input,Select,Spinner,EmptyState,Segmented}.tsx`; `components/SlotGrid.tsx`; `pages/owner/PumpForm.tsx` (create/edit, slot length 60/90/120/180, time and date pickers, live slot preview and count, "my pumps" list, active toggle, day slots via SlotGrid); `pages/farmer/Plots.tsx` (list, add/edit, bigha/decimal switch, pump search, default, delete with confirm); owner with no pump → `/o/pumps/new`. `i18n/format.ts`: `digits`, `taka`, `timeRange`, `date`, `todayDhaka`. Field-error codes translated via `field_error.*`.
- 328 backend tests (39 new).

**Assumptions / deviations**
- Field errors are returned as codes (`required`, `max_value`, `invalid_choice`, `after_open`, …), converted in `pumps/views.valid()` without changing `core/exceptions.py`.
- Slot state precedence: closed → mine (farmer's own active booking, even if past) → past (`slot_start <= now`) → taken → free. Owners see their pump's booked slots as `taken`.
- Farmers list/see only active pumps (an inactive pump's detail is 404 for farmers). Owners see all their pumps. Admins see all pumps but get 403 on slots (spec: F, O).
- A plot with any booking (not only active ones) cannot be deleted: bookings and bills reference it (`plot_in_use`).
- Owners may register more than one pump; the "Pump" menu item opens `/o/pumps/new`, which lists existing pumps with Edit links.
- `components/ui/Segmented.tsx` added (two-option toggles). Modal and Toast come when first needed.
- `pages/Settings.tsx` already had name + language from Phase 3; unchanged.

**How to verify**
- `pytest -q` → 328 passed; `npm run build`; `npm test -- --run` → 1 passed.
- New owner (e.g. `01912000001`, OTP `123456`) lands on `/o/pumps/new`. Enter "Rahim Mia pump", 06:00–18:00, 120 min, ৳100 → preview shows 6 slots → Register → edit page with day slots.
- Farmer (`01912000002`) → More → জমি: add "উত্তর জমি" 2 বিঘা (= 66 শতাংশ) with that pump (first plot = default), add a second plot.
- `GET /api/pumps/{id}/slots/?date=YYYY-MM-DD` → 6 slots.

## Phase 5 — Booking calendar and owner inbox (12 Dec 2026)

**Done**
- Backend `bookings/services.py` (create/confirm/remove/cancel via `state.transition`, then `notify`; R5 priority flag on create), `serializers.py` (Booking + TurnEvent shapes of 7.1), `views.py`/`urls.py` (`bookings` list/create with `date/status/pump/upcoming` filters, detail with `events`, `confirm`, `remove`, `cancel`; scoping 404, role 403).
- `notifications/`: `notify()` (in-app + SMS via template in the user's language, `SMS_ENABLED`, `SMS_FORCE_ENGLISH`), `templates.py` (booking_confirmed, booking_removed in bn + en; dates `6 Feb`), `notifications` + `notifications/read-all` endpoints. `booking_confirmed` SMS only if the farmer was not seen in the last 24 h.
- Frontend: `pages/farmer/Book.tsx` (pump → 15-day date strip → SlotGrid → plot → submit; paused pumps flagged; slot_taken refreshes slots), `Bookings.tsx` (upcoming/past tabs), `BookingDetail.tsx` (details, locked rate, removal reason, cancel with 2 h rule + confirm dialog), `pages/owner/Inbox.tsx` (requests priority first with badge, farmer name/phone/plot/area/slot, Confirm, Remove dialog with presets + text, confirmed upcoming list), `pages/Notifications.tsx` (renders `notif.<kind>`, marks read on open), notification bell with unread count (polls 30 s). New `components/ui/Modal.tsx`, `components/BookingStatusBadge.tsx`; `format.ts`: `timeOf`, `dayParts`, `addDays`.
- 357 backend tests (29 new).

**Assumptions / deviations**
- **`backend/config/urls.py` changed** (2 `include` lines for bookings and notifications) although not in the Phase 5 file list: the new endpoints need it.
- Notifications are sent from `bookings/services.py` after the transition (state.py unchanged; `on_transition` hook stays a no-op).
- `POST bookings` with an inactive/unknown pump or another farmer's plot → `validation_error` `does_not_exist` (not 404).
- Removal reason sent to the API = chosen preset text (in the owner's language) + optional free text; "Other" requires text. SMS reason is cut to 60 characters to stay within 2 segments.
- Notifications page marks all as read when opened (new items stay highlighted for that visit).
- Owner "Confirmed upcoming" list in the inbox also allows Remove (R10 allows confirmed bookings).

**How to verify**
- `pytest -q` → 357 passed; `npm run build`; `npm test -- --run` → 1 passed.
- Owner (with pump from Phase 4; the owner's Subscription must be `REGISTERED` — use `/dev/sms` "Simulate subscription notify" with the owner's number and REGISTERED, or set `SUBSCRIPTION_REQUIRED=0`).
- Farmer → বুকিং → choose tomorrow, slot 3 → send. Owner → অনুরোধ → নিশ্চিত করুন. Farmer → booking shows নিশ্চিত, rate ৳১০০ locked.
- Second farmer: slot 3 shows বুক করা; API returns 409 `slot_taken`.
- Owner removes a booking with a reason → farmer gets notification + SMS on `/dev/sms`.
- Cancel within 2 h of the slot is blocked (UI message + API 409).

## Phase 6 — Turn control, live status, bills, jobs (12 Dec 2026)

**Done**
- Backend: `bookings/live.py` (`live_for`, queue position, expected end), `bookings/services.py` (`turn_event` with `client_uuid` idempotency incl. concurrent duplicates, `no_show`, `auto_stop`; `bill_issued` to farmer and `turn_next` to the next farmer on stop; `turn_shifted` when the next estimated start moves ≥ 5 min), endpoints `bookings/{id}/events`, `bookings/{id}/live`, `bookings/{id}/no-show`, `pumps/{id}/day`, `bills`, `bills/{id}`. `billing/services.py`: `bill_params`, `auto_accept_bill`, `send_bill_reminder`. SMS templates for turn_next, turn_shifted, turn_no_show, bill_issued, bill_reminder, overrun_alert (bn + en).
- Jobs 1–6 of 6.8 in `core/jobs.py`; `python manage.py run_jobs [--loop 60]` prints one line per job; `dev/run-jobs` runs the same list.
- Frontend: `lib/billing.ts` (port of the engine) + `test/billing.test.ts` over `shared/billing_cases.json`; `components/TurnTimer.tsx` (ticks every second between polls), `EventLog.tsx`, `BillCard.tsx`; `pages/owner/Today.tsx` (day sheet, Start / No-show / Open turn, running banner, polls 5 s), `pages/owner/TurnControl.tsx` (big timer, Start, Pause with reason sheet + note, Resume, Stop with minutes × rate = amount dialog, expected end, make-up, overrun warning, event log, bill after stop); farmer `BookingDetail.tsx` live section (queue position / "you are next", timer, pause banner with reason, expected end, estimate, overrun, events, bill). `api/uuid.ts` (client_uuid with fallback for non-secure http).
- 378 backend tests (21 new), 18 frontend tests (17 new).

**Assumptions / deviations**
- **Files outside the Phase 6 list:** `backend/config/urls.py` (one `include` for billing URLs) and `backend/apps/applink/tests/test_dev.py` (its Phase 2 assertion `run-jobs == {}` is now the six job counts). The `pumps/{id}/day` route is registered in `bookings/urls.py` so `pumps/urls.py` stays unchanged.
- `Live.status` = engine status (`not_started|running|paused|stopped`); the booking status comes from the booking.
- `queue_position` is 0 when this booking is running/paused itself.
- `turn_next` on stop uses `max(next.slot_start, now)` as the start time in the SMS. `turn_shifted` on pause uses the expected end at that moment (no shift yet for a fresh pause); a resume or stop then reports the real shift.
- Overrun alert minutes = minutes past `expected_end` (the SMS says "running N min past its time").
- `Bill.is_paid` is `false` for now (ledger in Phase 7); BillCard links to `/o/bills/:id` and `/f/bills/:id` (pages in Phase 7).
- A completed booking row in Today links to TurnControl, which shows the bill.

**How to verify**
- `pytest -q` → 378 passed; `npm run build`; `npm test -- --run` → 18 passed. `python manage.py run_jobs` prints 6 lines.
- Owner: confirm a booking for **today** (slot starting within 30 min, or use a slot already started), open আজ → চালু করুন → বিরতি (বিদ্যুৎ নেই) → আবার চালু → বন্ধ করুন. Farmer's booking page updates within 5 s (timer, pause banner, then bill). `/dev/sms` shows `bill_issued` with the bill code.
- `/dev/sms` → "Run jobs now" shows the six job counts.

## Phase 7 — Bill accept/dispute, payments, ledger, dues (12 Dec 2026)

**Done**
- Backend `billing/ledger.py` (6.5: agreed/pending/disputed/paid/claimed/balance, FIFO `is_paid`, `oldest_unpaid_date`, merged entries, dues board), `billing/services.py` (`accept_bill`, `dispute_bill`, `resolve_bill` adjust/keep, `record_payment` (idempotent by `client_uuid`), `claim_payment`, `decide_claim` confirm/reject, `remind_dues` once per 24 h), endpoints of 7.2 for bills actions, payments, `pumps/{id}/farmers`, `ledger`, `dues`, `dues/remind`. Notifications `bill_disputed`, `bill_resolved`, `payment_recorded`, `payment_claimed`, `dues_reminder` (+ `bill_auto_accepted` from Phase 6); SMS templates translate `{result}` and `{method}`.
- Frontend: `components/BillBreakdown.tsx` (run intervals, pauses with reasons, minutes × rate = amount, original vs adjusted, paid, clock flag, short rules), `BillList.tsx` (tabs), `PaymentFields.tsx`; farmer `Bills`, `BillDetail` (Accept / Dispute with claimed minutes + reason and live amount preview, auto-accept countdown, kept → accept), `Ledger` (per-pump summary cards, entries, "I paid" claim); owner `Bills`, `BillDetail` (billed vs claimed panel, Adjust with amount preview / Keep with note), `Dues` (oldest first, total, Remind, Record payment link with prefill), `Payments` (record with farmer from `pumps/{id}/farmers`, cash/bKash + TrxID, claims to confirm/reject, recent list).
- 403 backend tests (25 new).

**Assumptions / deviations**
- `pumps/{id}/farmers` is implemented and routed in the billing app (pumps files are not in the Phase 7 list).
- Dues reminder limit uses existing `dues_reminder` notifications (no new field); reminding a farmer with balance ≤ 0 → 400 `nothing_due`.
- Dispute requires a non-empty reason (SMS disputes in Phase 9 send "SMS").
- Owner payments: `farmer_id` must be a farmer who booked that pump; farmer claims only at pumps they booked. Rejected claims are kept for history and not counted.
- Confirming a farmer's claim sends `payment_recorded` (SMS) like an owner-recorded payment; rejecting sends nothing.
- Ledger entries show payments of all statuses (rejected ones with a red badge).
- `Bill.is_paid` is now computed (FIFO) in bill list/detail.
- Bills "needs answer" tab = `pending` + `kept` (kept bills can still be accepted).

**How to verify**
- `pytest -q` → 403 passed; `npm run build`; `npm test -- --run` → 18 passed.
- After a Phase 6 turn: farmer → বিল → open the bill → "বিল মেনে নিন". Owner → আরও → পেমেন্ট → choose the farmer, ৳150, bKash, TrxID → জমা লিখুন. Both ledgers (farmer হিসাব, owner বাকি) show ৳0 and the bill shows পরিশোধিত.
- Another turn: farmer → আপত্তি দিন, 80 মিনিট → owner → বিল → open → "দাবি মেনে নিন" → bill 80 মিনিট / ৳১৩৩, farmer SMS on `/dev/sms`.
- Owner → বাকি: oldest first; "মনে করিয়ে দিন" sends an SMS once; a second try within 24 h shows the wait time.

## Phase 8 — Dashboards (farmer, owner, admin) (12 Dec 2026)

**Done**
- Backend `apps/dashboard/` (views + urls, no models): `dashboard/farmer`, `dashboard/owner`, `admin/stats`, `admin/users` (+ PATCH `is_active`, audited with source `admin`), `admin/pumps`, `admin/sms`, `admin/audit`; admin lists paged by 50.
- Frontend: farmer Home (next-turn card with live timer / queue, bills to answer with one-tap Accept, balance per pump, Book + Ledger shortcuts; polls 5 s), owner Home (plan banner when not REGISTERED, running turn card with timer, 5 counters linking to Inbox/Bills/Dues/Payments, today's timeline; polls 5 s), admin Dashboard (stat cards, bills by status, SMS sent/failed/received, subscriptions, link to Django admin), Users (search, role filter, activate/deactivate, table ≥ md / cards on mobile, pager), Pumps, SMS log (phone filter), Audit (before/after). New `components/StatCard.tsx`, `components/ui/Pager.tsx`.
- 421 backend tests (18 new). Timing on a throwaway DB with 30 completed turns: `dashboard/owner` 10 ms, `dashboard/farmer` 13 ms (test client, average of 5).

**Assumptions / deviations**
- `dashboard` is not added to `INSTALLED_APPS` (no models; settings are not in the Phase 8 file list). It is routed via `config/urls.py`.
- `admin/stats.applink_base_size` returns `null` until Phase 10 (task 4 there).
- An admin cannot deactivate their own account (409 `cannot_deactivate_self`).
- Deactivated users are refused on refresh (Phase 3) and on every request (simplejwt checks `is_active`), so they are logged out on their next refresh.
- Owner dashboard creates a missing `Subscription(UNREGISTERED)` row if an owner somehow has none.
- The plan banner links to `/o/subscription` (page arrives in Phase 10).

**How to verify**
- `pytest -q` → 421 passed; `npm run build`; `npm test -- --run` → 18 passed.
- Farmer home after the Phase 6–7 scenario: next turn, bills to answer (Accept works from home), balance per pump.
- Owner home: counters match Inbox / Bills / Dues / Payments; with a running turn a blue card with the timer appears; set the plan to UNREGISTERED on `/dev/sms` → amber banner.
- Admin (`/admin-login`): stats; Users → deactivate a farmer → that farmer's next API call/refresh logs them out; activate again.

## Phase 9 — SMS fallback commands (12 Dec 2026)

**Done**
- `apps/smsbot/parser.py` (normalization, keyword rule, argument validation → `Command` or `ParseError`) and `handlers.py` (`handle_inbound` for every command of section 9 through the same services with `source="sms"`; DomainError → short reply). Wired into the `sms/receive` webhook and `dev/sms/inbound` (Phase 2 placeholder reply removed).
- Reply texts in bn + en in `notifications/templates.py` (`SMS_REPLIES`, `reply()`, 2-segment cut).
- `docs/sms-commands.md`: implementation notes + example table.
- 496 backend tests (75 new: 44 parser, 31 handler incl. the Karim turn through SMS = 90 min / ৳150).

**Assumptions / deviations**
- **Files outside the Phase 9 list:** `backend/apps/applink/tests/test_dev.py` and `test_webhooks.py` asserted the Phase 2 placeholder reply ("PaniPala: command received"); they now expect the farmer help text.
- `smsbot` has no models and is not in `INSTALLED_APPS` (settings not in the file list).
- Unknown/malformed/missing keyword all answer with the role's help (no separate "unknown" text). Admin senders get a one-line "commands are for farmers and owners".
- Unregistered senders get the Bangla text unless `SMS_FORCE_ENGLISH=1` (their language is unknown).
- `NO` with minutes ≥ billed (pending bill) → "minutes must be less than {billed}" before calling the service; other states → "cannot be done right now".
- `STATUS` picks the running/paused turn, else the next upcoming one that has not ended.
- Unexpected exceptions in a handler are logged and answered with the generic reply, so Applink always gets `S1000`.

**How to verify**
- `pytest -q` → 496 passed; frontend build + 18 tests unchanged.
- `/dev/sms` → simulate from a farmer (e.g. `01412000003` Salma with a plot linked to the pump): `PANI SLOT <day>` → free slots; `PANI BOOK <day> 4` → booking appears in the owner's Inbox; after a turn `PANI OK <code>` → bill accepted; `PANI DUE` → balance.
- From the owner: `PANI START <bookingCode>` (within 30 min of the slot) → `PANI PAUSE` → `PANI RESUME` → `PANI STOP` → bill code and amount; the farmer gets the bill SMS.

## Phase 10 — Owner subscription (Owner Plan ৳50/month) (12 Dec 2026)

**Done**
- `subscriptions/services.py`: `subscribe`, `unsubscribe`, `refresh` (getSubscriberChargingInfo → status + last charge), full `apply_notify` (8.4), `base_size`; every change audited, `plan_status` notification on status change. `serializers.py`, `views.py`, `urls.py` (`subscription`, `/subscribe`, `/unsubscribe`, `/refresh`).
- Plan gate (6.6) was already enforced in the state machine (create/confirm/start → 403 `plan_inactive`; pause/resume/stop allowed); `plan_active` on pumps; farmers keep read access to bills and ledger — now covered by Phase 10 tests.
- `admin/stats.applink_base_size` from `subscription_base_size()`.
- Frontend `pages/owner/Subscription.tsx`: ৳50/month "charged to your Banglalink balance", status badge, benefits, Subscribe / Unsubscribe with confirm dialog, "Waiting for Applink confirmation" while PENDING, Refresh status, last charge / frequency / last update, Banglalink warning for non-Banglalink owners. Route `/o/subscription` (owner Home banner from Phase 8 links here).
- 512 backend tests (16 new).

**Assumptions / deviations**
- **File outside the Phase 10 list:** `backend/apps/dashboard/views.py` (one line: `applink_base_size` now calls `subscriptions.services.base_size()`), as required by task 4.
- `applink/mock.py` and `webhooks.py` needed no change: the mock already calls the notify handler back, which now runs the full `apply_notify`.
- After `subscription/send`, the service re-reads the DB: if the notify callback already set REGISTERED (mock auto-confirm), that status is kept; otherwise the response status is stored (PENDING/REGISTERED).
- `plan_status` is in-app only (spec: no SMS); its text shows the raw status (REGISTERED/PENDING/UNREGISTERED).
- No automatic polling on the Subscription page (polling is limited to live/day/dashboard queries); the owner presses "Refresh status".

**How to verify**
- `pytest -q` → 512 passed; `npm run build`; `npm test -- --run` → 18 passed.
- New owner (`01912000007`, OTP 123456) → register a pump → home shows the amber banner → মালিক প্ল্যান → "প্ল্যান চালু করুন" → confirm → status চালু (REGISTERED). Django admin → Applink call logs shows `/subscription/send` (outbound) and the notify callback (inbound). A farmer can now book this pump.
- `/dev/sms` → "Simulate subscription notify" with the owner's number + UNREGISTERED → farmer's Book page shows the pump as "বন্ধ" and booking returns plan_inactive; the farmer's bills and ledger still load.

## Phase 11 — PWA and offline (12 Dec 2026)

**Done**
- PWA: `vite-plugin-pwa` (autoUpdate, manifest "PaniPala", `lang: bn`, theme `#047857`, standalone, icons 192/512/maskable + apple-touch-icon), Workbox precache of the app shell (JS, CSS, HTML, self-hosted fonts, icons; 24 entries); no runtime cache for `/api/*`. Icons are a white water drop on emerald, generated as PNG by a dependency-free Node script.
- `src/offline/`: `db.ts` (Dexie: `queryCache`, `outbox`), `persister.ts` (persists `dashboard`, `bookings`, `bills`, `ledger`, `plots`, `pumps/…/day` query results, 7-day max age, hydrated before first render), `outbox.ts` (queue, ordering, `runOrQueue`, `applyQueued` = server snapshot + queued turn events through `lib/billing.ts`), `sync.ts` (POST `/api/sync` on `online`, app start and every 30 s; ok → removed, failed → kept with error), `useOutbox.ts`. `components/OfflineBanner.tsx` ("Offline — actions will sync later", queued count, Send now, Not synced list with Discard).
- TurnControl (Start/Pause/Resume/Stop), farmer BillDetail (Accept/Dispute) and owner Payments (Record) queue offline or on a network error with the same `client_uuid`; the turn timer keeps running from local events.
- Backend `core/sync.py` + `POST /api/sync` (ordered, one transaction per action, same services, `source = offline_sync`, idempotent).
- 521 backend tests (9 new), 25 frontend tests (7 new in `outbox.test.ts`).

**Assumptions / deviations**
- **Files outside the Phase 11 list:** `backend/apps/bookings/urls.py` (route for `sync/`), `frontend/src/auth/AuthContext.tsx` (keep the cached user and tokens when `/me` fails only because there is no network; clear the offline cache and outbox on logout), `frontend/src/api/client.ts` is in the list (a refresh that fails for lack of network no longer logs out).
- Own small persister instead of `@tanstack/query-persist-client` (no new dependency); mutations use `networkMode: 'always'` so they can fall back to the outbox.
- Accept/dispute repeats are detected from the bill state (Bill has no `client_uuid`).
- The icon generator script is not in the repo (Phase 11 file list allows only `public/icons/*`); only the PNGs are committed.
- The service worker is active only in a production build (`npm run build && npm run preview`), not in `npm run dev`.

**How to verify**
- `pytest -q` → 521 passed; `npm run build` (PWA, `sw.js`, manifest); `npm test -- --run` → 25 passed.
- `npm run build && npm run preview -- --port 5173` (port 5173 matches `CORS_ALLOWED_ORIGINS`), open http://localhost:5173 in Chrome → DevTools → Application → Manifest shows "Installable"; install icon in the address bar.
- Log in as owner, open a running turn → DevTools Network "Offline" → Pause (power cut) → Resume: the dark "Offline" banner shows "2 waiting", the timer stops and continues locally. Back online → banner disappears within seconds; event log shows the events with "অফলাইন থেকে" (offline_sync); stop → bill is correct.
- Reload while offline: shell and cached pages (home, bookings, bills, ledger, today) still load.

## Phase 12 — i18n polish, responsive and accessibility pass (12 Dec 2026)

**Done**
- i18n: `test/i18n.test.ts` now checks (1) identical key sets, (2) every literal `t('…')`/`labelKey` used in the code exists in bn and en (scans all sources), (3) no empty strings, (4) Bangla values are really Bangla (only brand/code words allowed), (5) `{{placeholders}}` match. Remaining hard-coded words removed (dev page status options).
- Bangla formatting everywhere in bn: phone numbers via new `format.phone()` (Bangla digits, `01…` form), full month names (`১২ ডিসেম্বর, ২০২৬`), time ranges never break across lines (word joiners), seconds only in SMS logs.
- Responsive: checked in Microsoft Edge (headless) at 360 px and 1280 px on 22 pages (farmer, owner, public): **0 px horizontal overflow on all 44 loads, no JS errors**; screenshots reviewed for Home, Book, BillDetail, live booking, owner Home, TurnControl, Dues, Rules. Fixes: bill table times on one line, 15-day date strip wraps on desktop instead of scrolling.
- Accessibility: skip-to-content link, focus moved to the page content on navigation, global `:focus-visible` outline, `prefers-reduced-motion`, all touch targets ≥ 44 px (offline banner buttons were 36 px), long words wrap (`overflow-wrap: anywhere`), status colour always paired with text.
- Loading skeletons (`components/ui/Skeleton.tsx`) on every list and home page; toasts (`components/ui/Toast.tsx`) when a background refresh fails with `error.<code>` text (first loads keep their inline error; network errors are covered by the offline banner).
- "How billing works" page `/rules` (public): R1–R12 with titles in plain Bangla/English + Karim example; linked from every bill ("সব নিয়ম দেখুন").
- Tests: 521 backend (unchanged), 29 frontend (4 new i18n checks).

**Assumptions / deviations**
- The screenshot tooling (`playwright-core` + Edge) ran from a scratch folder, not the project; nothing was added to `package.json`.
- Admin pages were not screenshotted (desktop-first, cards on mobile from Phase 8); the farmer/owner/public pages were.
- Codes stay ASCII in Bangla mode (booking/bill codes, `mock`, `DELIVERED`, audit action names) — spec allows codes and brand names.

**How to verify**
- `npm test -- --run` → 29 passed; `npm run build`.
- Switch to বাংলা, browse every page: Bangla digits, dates, ৳; English only for codes/brands. Resize to 360 px and 1280 px: no sideways scrolling.
- Keyboard: Tab from the top → "মূল অংশে যান" appears; focus ring is always visible.
- Any bill → "বিল কীভাবে হয়?" → "সব নিয়ম দেখুন" → R1–R12 page.

## Phase 13 — Seed data, demo script, README, CI (12 Dec 2026)

**Done**
- `python manage.py seed_demo [--reset] [--force]` (`backend/apps/core/management/commands/seed_demo.py`):
  - Users: admin `01900000000` (password `DEMO_ADMIN_PASSWORD`), owner Rahim Mia (plan REGISTERED, through the mock subscribe flow), and farmers Karim, Salma Begum, Jamal, Rina and Habib (Robi number).
  - Pump "রহিম মিয়ার পাম্প": Sherpur, Bogura, electric, ৳100/h, 120 min slots, 06:00–18:00.
  - Plots: Karim has উত্তর জমি 66 dec (default) and দক্ষিণ জমি 50 dec; Salma has one plot of 33 dec.
  - Past 10 days:
    - 12 completed turns, with bills in all six statuses (pending, accepted, auto_accepted, disputed, adjusted, kept). Several turns have power-cut or pump-fault pauses.
    - Cash and bKash payments, one farmer_claimed bKash payment, one no-show, one removed booking.
    - Two bills accepted by SMS (`PANI OK`), a `PANI DUE`, and a dues reminder.
  - Today:
    - Karim's power-cut turn: 06:02 → 08:07 with 06:47–07:22 paused = 90 min, ৳150, pending.
    - Karim's confirmed turn on দক্ষিণ জমি in the current or next slot.
    - Salma's booking request for the next free slot.
  - Everything is replayed through the real services with a travelling clock (time-machine), so the SMS history, notifications, audit log, bill codes and ledger are what the app itself would produce.
  - Prints the logins, bill counts, today's booking codes and the dues.
  - Refuses when `DJANGO_DEBUG=0` and `APPLINK_MODE=live` unless `--force`. Refuses to seed over existing demo data without `--reset`.
- `docs/demo-script.md`: a 2-minute plan with three windows (owner, farmer in a private window, `/dev/sms`), exact clicks in Bangla, numbers, and SMS commands. Also lists the expected ledger figures, optional extra shots, and how to reset between takes.
- `README.md` (full): what it is, Applink APIs used and where in the code, a mermaid architecture diagram, setup (Windows and macOS/Linux), demo logins, billing rules, SMS commands, jobs, mock vs live, environment variables, tests/CI, known limitations including the OTP-subscription risk, libraries with licences (read from the installed packages), AI tools used, and AppQuest declaration placeholders.
- `.github/workflows/ci.yml`: backend on Python 3.12 (`manage.py check`, `makemigrations --check`, `pytest -q`) and frontend on Node 24 (`npm ci`, `npm run build`, `npm test -- --run`).
- Tests: `apps/core/tests/test_seed_demo.py` (8 tests):
  - Seed three times (twice with `--reset`), with the ledger totals recomputed from the tables each time.
  - Bill statuses, payments and the SMS history.
  - Seeding at 07:00 (power-cut turn on yesterday) and at 17:45 (upcoming turns on tomorrow).
  - The rerun guard, the live-mode refusal, other users kept on reset, and the admin login.
  - A full API walk-through of the demo script: OTP login, accept ৳150, confirm Salma, start/pause/resume/stop, `PANI OK` / `PANI DUE`, record a bKash payment → Karim's balance ৳0.
- Totals: 529 backend tests and 29 frontend tests pass; the build passes.

**Assumptions / deviations**
- The proposal (Appendix F) is not in the repo. The demo script follows the MASTER_PROMPT product flow and says so.
- **Plots for Jamal, Rina and Habib:** the spec lists plots only for Karim and Salma, but a booking needs a plot, so Jamal, Rina and Habib get one plot each: পূর্ব জমি 40, খালপাড়ের জমি 33, নদীর ধারের জমি 45.
- **Season dates:** the season stays 2026-12-01 → 2027-05-31. It is widened only if the demo is seeded on a date where the past 10 days or the next 14 days fall outside it.
- **Seeding time of day:**
  - Run before 08:12, Karim's power-cut turn is placed on yesterday, still a pending ৳150 bill.
  - Run after 17:30, Karim's confirmed turn moves to tomorrow 08:00.
  - Both cases are printed as notes.
- **No real SMS during seeding:** the command always uses the mock adapter (`APPLINK_MODE=mock`, `SMS_ENABLED=1`), even with `--force`, so the demo numbers never get a real SMS.
- **Reset and the audit log:** `--reset` deletes the demo users, their pump, plots, bookings, events, bills, payments, SMS and OTP rows. AuditLog rows are kept because they are append-only; their actor becomes empty. Other users (for example your own superuser) are untouched.
- **Notifications:** those older than one day are marked read; the last day's stay unread for the demo.
- **time-machine at run time:** `seed_demo` uses `time-machine`, which was already in `requirements.txt` (one file for app and tests), so production installs have it.
- **CI Python version:** CI uses Python 3.12, the spec's target. Local development is on 3.13.

**How to verify**
- `cd backend; python manage.py seed_demo --reset` → prints the logins, the bills (pending 2, accepted 6, auto_accepted 2, disputed 1, adjusted 1, kept 1), today's booking codes and the dues.
- A fresh copy of the repo (only the files git sees) followed the README: venv + pip + migrate + seed_demo + `npm ci` + build in **108 s**.
- Follow `docs/demo-script.md` with the three windows. Karim's ledger ends at ৳০ after the bKash payment.
- `pytest -q` → 529 passed. `npm run build` and `npm test -- --run` → 29 passed.
## Phase 14 — Deploy: Azure VM + Neon + Vercel (13 Dec 2026)

**Done**
- **Production settings** (`backend/config/settings.py`, only when `DJANGO_DEBUG=0`):
  - The server refuses to start with the default `change-me` secret key.
  - HTTPS: `SECURE_PROXY_SSL_HEADER`, an SSL redirect (except `/api/health/`), secure cookies, and HSTS for 1 hour without subdomains or preload.
  - Headers: nosniff, `Referrer-Policy: same-origin`, `X-Frame-Options: DENY`.
  - Static files: WhiteNoise `CompressedManifestStaticFilesStorage`.
  - Postgres: `conn_max_age=60`, health checks, `ssl_require`, and server-side cursors disabled (Neon's pooler is PgBouncer).
  - Logging to stdout in all modes.
  - Development behaviour (`DJANGO_DEBUG=1`) is unchanged.
- **Gunicorn and containers:**
  - `backend/gunicorn.conf.py`: bind `0.0.0.0:8000`, workers `min(2*CPU+1, 4)`, timeout 30, logs to stdout.
  - `backend/Procfile`: `web` (Gunicorn) and `worker` (`run_jobs --loop 60`).
  - `backend/Dockerfile`: `python:3.12-slim`, collectstatic at build time, a non-root user, `CMD gunicorn`. Plus `backend/.dockerignore`, which keeps `.env`, the database and `.venv` out of the image.
- **Server configs in `deploy/`:**
  - `nginx/panipala.conf`: reverse proxy, `client_max_body_size 1m`, `X-Forwarded-Proto`. It **overwrites** `X-Forwarded-For` with the real client IP rather than appending to it, so clients can't fake the IP the app uses for webhook allow-listing and OTP rate limits.
  - `systemd/panipala.service`: Gunicorn on 127.0.0.1:8000.
  - `systemd/panipala-jobs.service`: the jobs loop.
- **Frontend:** `frontend/vercel.json`, with the SPA rewrite to `/index.html` and no caching for `sw.js` and the manifest.
- **`docs/deploy.md`:**
  - Neon (Singapore, pooled string), Vercel (root `frontend`, `VITE_*` variables).
  - The Azure VM: how it was built, cloning (public repo or read-only deploy key), venv, the production `.env`, migrate / collectstatic / `check --deploy` / seed, systemd, Nginx plus certbot.
  - Updating after a commit, logs, the Applink callback URLs and IP, a 10-step smoke test, troubleshooting, and other hosts (Docker, Procfile, DigitalOcean).
- **Server prepared with Alice** (not in git):
  - Azure for Students VM, Ubuntu 24.04, Malaysia West, user `panipala`.
  - Static Standard IP `74.156.17.58`, verified as its **outbound** IP with `api.ipify.org`.
  - DNS name `panipala-api.malaysiawest.cloudapp.azure.com`.
  - Python 3.12.3, nginx, certbot, ufw (22, 80, 443) and 2 GB swap.

**Assumptions / deviations**
- **Azure VM instead of the spec's DigitalOcean droplet.** Alice has Azure for Students credit. The spec allows other hosts with a fixed outbound IP, and DigitalOcean is kept as an alternative in `docs/deploy.md`.
- **Region:** the student policy allows only Indonesia Central, Japan East, Malaysia West, Korea Central and UAE North. Southeast Asia and Central India were refused. Malaysia West is the closest of these to Neon's Singapore database.
- **Binding:** systemd binds Gunicorn to 127.0.0.1 (overriding the spec's `0.0.0.0` in `gunicorn.conf.py`), so only Nginx can reach it.
- **No new environment variables.** The production values go in the existing keys.
- **HSTS without subdomains or preload:** `check --deploy` reports `security.W005` and `security.W021`. These are deliberate, because the API lives on the shared `cloudapp.azure.com` domain.
- **The hosted demo stays in mock mode** (`APPLINK_MODE=mock`, `DEV_TOOLS_ENABLED=1`) until Phase 15: the OTP is `123456` for every number, and `/dev/sms` is public. This is acceptable for seeded demo data only.

**How to verify**
- `DJANGO_DEBUG=0 DJANGO_SECRET_KEY=<random> python manage.py check --deploy` → no errors; 2 warnings (W005, W021, explained above).
- Production settings checked with Django's test client (`DJANGO_DEBUG=0`, after `collectstatic`):
  - `/api/health/` over HTTP → 200.
  - `/api/me/` over HTTP → 301 to HTTPS; over HTTPS without a token → 401.
  - Admin CSS served by WhiteNoise with a hashed name → 200.
  - HSTS `max-age=3600`.
- `pytest -q` → 529 passed (unchanged).
- `docker build -t panipala-api backend`: **not completed on the dev PC.** The local Docker engine crashed while pulling `python:3.12-slim`, with about 0.7 GB of RAM free. Alice should run it on her PC after closing other apps. The Azure deploy doesn't use Docker.
- The live check (frontend ↔ backend over HTTPS, PWA install from the Vercel URL) happens while following `docs/deploy.md` together with Alice.
**Live deployment (13 Dec 2026, with Alice)**
- Frontend: https://pani-pala.vercel.app (Vercel, root `frontend`).
- API: https://panipala-api.malaysiawest.cloudapp.azure.com (Azure VM, Gunicorn + jobs loop under systemd, Nginx, Let's Encrypt certificate via certbot).
- Database: Neon, Singapore, pooled connection. `migrate`, `collectstatic` and `seed_demo` were run on the server.
- Checks on the server:
  - `check --deploy`: only W005 and W021.
  - `/api/health/`: `{"status":"ok","applink_mode":"mock"}`.
  - `panipala` and `panipala-jobs` are both active.
- Owner login on the Vercel URL (mock OTP `123456`) works and shows the seeded demo data.
- Outbound/static IP for Applink: `74.156.17.58`.

## Extra (outside the phase plan) — Landing page and app logo (15 Dec 2026, requested by Alice)

**Done**
- **Public landing page at `/`** (`pages/Landing.tsx`). Logged-out visitors see it; logged-in users still go straight to their home page (`PublicOnly`). The old `RootRedirect` (`/` → `/login`) is gone.
  - Sections: hero with an animated field-and-water drawing, 3 key points, how it works (4 steps), Karim example bill (90 min, 35 min power cut at ৳0, ৳150), for farmers / for pump owners (Owner Plan ৳50/month), SMS commands, 4 FAQ items, final call to action, and a footer with "© {year} … All rights reserved."
  - Every "Get started" button goes to `/login`, because sign-up starts with the phone number and OTP.
  - All copy comes from the existing rules (R1–R12), the Owner Plan text and `docs/sms-commands.md`. The SMS short code is not shown, because the app doesn't show it anywhere else.
  - Drawing animation: plain CSS inside the SVG (drop bobs, sun glow pulses, back hills rise and fall, plants sway). It only runs under `prefers-reduced-motion: no-preference`; otherwise the drawing is still.
  - New `landing.*` keys in `bn.json` and `en.json`, using the app's existing Bangla terms (হিসাব, পেমেন্ট).
- **App logo (পা mark, supplied by Alice)**:
  - `public/logo.png` and `components/Logo.tsx`, shown next to the app name on the landing page, auth pages, rules page, top bar and sidebar.
  - Browser tab: `public/favicon.png` replaces Vite's default `favicon.svg` (deleted).
  - PWA icons regenerated from the logo: `icon-192`, `icon-512`, `icon-maskable-512`, `apple-touch-icon`. The maskable and Apple icons fill the corners with the logo green `#0e4b3a`.
  - `index.html` and `vite.config.ts` (`includeAssets`) point at the new files.

**Assumptions / deviations**
- Not part of MASTER_PROMPT; Alice asked for it directly. No backend, API or environment changes.
- The logo source is 192×192, so the 512 px icons are upscaled and a little soft. A 512 px or SVG source would make them sharp.
- The icons were generated and the screenshots taken with headless Chrome from a scratch folder; nothing was added to `package.json`.

**How to verify**
- `npm test -- --run` → 29 passed; `npm run build`.
- Logged out, open `/`: the landing page shows in Bangla and English, with no sideways scrolling at 360 px. On desktop it's about 3.5 screens long.
- Logged in, open `/`: you go to your role's home page.
- Turn on reduced motion in the OS: the drawing stops moving.
- The browser tab and an installed PWA show the পা logo.
- Not deployed yet: Vercel picks it up on the next push.

## Add-on — Per-bigha (season) billing mode (`docs/BIGHA_MODE.md`, from 18 Dec 2026, requested by Alice)

Baseline before any change: backend 537 passed, frontend 29 passed.

### Step 2 — Models, migrations, engine

**Done**
- `billing/engine.py` (still pure): `BIGHA_DECIMALS = 33`, `season_total`, `split_installments`, `installment_amount`, `installment_due_dates` (R15–R17). Bad input raises `ValueError`.
- `shared/season_cases.json`: every vector from BIGHA_MODE 4.1 (totals, adjust_first, adjust_last, due dates). `shared/billing_cases.json` is unchanged.
- Models:
  - `pumps.Pump` + `billing_mode` (`hourly` default | `per_bigha`), `bigha_rate` (null, 1–20000), `installments` (default 1, 1–3).
  - `bookings.Booking` + `billing_mode` (default `hourly`), `agreement` (FK, null), `run_seconds`, `paused_seconds` (null).
  - New `billing.SeasonAgreement` with `uniq_agreement_per_plot_season`.
  - `billing.Bill` + `kind` (`turn` default | `season`), `agreement`, `installment_no`, `installment_count`, `area_decimal`, `claimed_area_decimal`, `due_date`. `booking` is now nullable. Constraints `uniq_season_installment` and `bill_kind_links`.
- Migrations: `pumps/0002_bigha_mode`, `billing/0002_bigha_mode`, `bookings/0002_bigha_mode`, and the reversible data migration `bookings/0003_backfill_run_record` (copies run/paused seconds from each turn bill to its booking).
- Django admin: `SeasonAgreement` (read-mostly, filters by status and pump, installments inline, status edits audited); new fields shown on Pump, Booking and Bill admin.
- Tests: `billing/tests/test_season_engine.py` (test 1), `bookings/tests/test_bigha_migration.py` (test 2).

**Assumptions / deviations**
- `Booking.billing_mode` repeats the two choices inline instead of importing `Pump.BillingMode`, to keep `bookings.models` free of a pumps import.
- Admin changes were not audited anywhere before; only the new `SeasonAgreement` admin writes `agreement.admin_update`.

**How to verify**
- `pytest -q` → 559 passed (537 + 22). `makemigrations --check` → no changes.
- Seeded DB: `migrate`, `seed_demo`, roll `bookings`/`billing`/`pumps` back to `0001`, `migrate` again → 1 pump, 17 bookings, 13 bills, all hourly/turn, 13/13 completed turns have a run record matching their bill.

### Step 3 — Services, API, SMS, jobs

**Done**
- `billing/season.py` (new): `attach_agreement` (R14, called by `bookings.state` on confirm inside its transaction, `select_for_update` on the pump plus the unique constraint for races), `issue_installment` (idempotent), `adjust_season_bill` (R17), `check_area_claim`, `billing_mode_locked` (R13), `issue_due_installments`, `close_finished`, notification params.
- `bookings/state.py`: confirm copies the pump's mode; per-bigha bookings link to the agreement (`locked_rate` stays null). Stop stores `run_seconds`/`paused_seconds` in both modes and creates a turn Bill only in hourly mode.
- `bookings/services.py`: per-bigha confirm sends `booking_confirmed` with the season variant (always by SMS when it starts an agreement) and `bill_issued` for installment 1; per-bigha stop sends `turn_recorded` instead of `bill_issued`.
- `billing/services.py`: `bill_params`, dispute and resolve branch on `bill.kind`. Season dispute takes `claimed_area_decimal` (400 `invalid_claim` outside 1..area−1); adjust updates the agreement and this bill.
- `pumps`: `PATCH pumps/{id}` takes `billing_mode`, `bigha_rate`, `installments` (409 `billing_mode_locked`); per-bigha needs `bigha_rate` (400 `required`). Pump JSON adds `billing_mode_locked`.
- API (only added keys): Booking + `billing_mode`, `agreement_id`, `run_seconds`, `paused_seconds`, `season_preview`; Live + `billing_mode` (`estimated_amount_taka` null in per-bigha); Bill + `kind`, `agreement_id`, `installment_no`, `installment_count`, `area_decimal`, `claimed_area_decimal`, `due_date`, `season_total_taka`. New `GET agreements/` (`?pump=&farmer=&status=`) and `GET agreements/{id}/`. Ledger entries + `kind`, `installment_no`, `installment_count`.
- SMS: templates `booking_confirmed_season`, `bill_issued_season`, `bill_disputed_season`, `bill_resolved_season`, `turn_recorded` (picked when `params.mode == "season"`). `PANI NO <code> <decimals>` on season bills, `PANI STOP` reply `stopped_season`, `err_bad_area`, HELP mentions decimals.
- Jobs: `issue_season_installments`, `close_finished_agreements` (both idempotent; `run_jobs` prints them). Reminder and auto-accept pick up season bills unchanged.
- Offline: the existing `bill_dispute` action accepts `claimed_area_decimal` for season bills (no new action type).
- Tests: `billing/tests/test_season.py` (51 tests, spec tests 3–13).

**Assumptions / deviations**
- Five existing tests compare exact key lists (Booking, Live, Bill, Pump JSON, run-jobs output). The new keys were added to those lists; no existing value changed.
- `GET agreements/{id}` returns the installments as `bills` (not `installments`), because `installments` is already the agreement's count field. Agreement JSON also has `paid_taka` (season bills fully covered by FIFO payments) for the season pages.
- `season_preview` also carries `installments`, for the Book page text.
- Owner-facing `bill_disputed_season` SMS added: the hourly text says "claims N min", which is wrong for an area claim.
- R17 "later installments use the new total": a later installment that is already issued and still `pending` is recomputed on adjust (audited as `bill.recompute`), so the season keeps adding up to the agreed total. Agreed, disputed and kept installments never change.
- A per-bigha pump without `bigha_rate` cannot exist through the API; if one is made in Django admin, confirm returns 409 `bigha_rate_missing`.

**How to verify**
- `pytest -q` → 610 passed; `makemigrations --check` clean; `manage.py check` clean.
- Walkthrough against `runserver` on a seeded scratch DB: owner creates a per-bigha pump (৳1500/bigha, 2 installments); Salma adds a 66-decimal plot and books (preview ৳3000, no agreement yet); owner confirms (agreement 1, installment 1 = ৳1500, due 1 Dec); `PATCH billing_mode` → 409 `billing_mode_locked`; Salma disputes 60 decimal; owner adjusts → total ৳2727, installment ৳1363; ledger shows "season 1/2" at ৳1363; `/dev/sms` shows the Bangla season SMS; `run-jobs` lists both new jobs. Start/Stop was not run against the server (its clock was 23:35, so no slot could start); it is covered by the tests.

### Step 4 — Frontend

**Done**
- `api/types.ts` mirrors the new API (BillingMode, SeasonPreview, Agreement/AgreementDetail, season Bill fields, Live `billing_mode`, ledger entry labels). `api/endpoints.ts`: `listAgreements`, `getAgreement`, `disputeSeasonBill`.
- `lib/billing.ts` ports `seasonTotal`, `splitInstallments`, `installmentAmount`, `installmentDueDates`; `test/season.test.ts` runs `shared/season_cases.json`. `lib/area.ts`: `useAreaText`, `useRateLabel`, `useBillSummary`.
- Owner pump form: Billing card (Per hour / Per bigha), rate per bigha, installments 1/2/3, live "3 bigha = ৳4,500" example; disabled with the reason when `billing_mode_locked`.
- Pump rate label (`৳100/hour` or `৳1500/bigha · season`) in the Book pump list and the plot pump search. Book page: season-charge card under the plot picker (new plan, already in plan, or no rate yet).
- Owner Inbox: mode badge; per-bigha requests show the season preview.
- TurnControl and the farmer's live view: no ৳ estimate in per-bigha mode ("Season plan · run time is recorded"); per-bigha stop dialog says there is no separate bill. Finished per-bigha turns show a Run record card (`components/RunRecord.tsx`).
- Bills: season bills read "Season installment 1/2 · area × rate/bigha = total" in cards, lists, home and ledger. `components/SeasonBillBreakdown.tsx`: plot, area, rate per bigha, season total, this installment, due date, all installments, R14–R17. Farmer dispute asks "Your plot size" (bigha or decimal) and sends `claimed_area_decimal` (also offline); owner dispute panel shows billed vs claimed area and the new season total.
- New Season page: `/o/season` (pump filter) and `/f/season`, with total, billed, paid, turns, water hours, hours per bigha, installments and water log. Added to both More menus.
- "How billing works": per-bigha section with R13–R17, the 3 bigha × ৳1500 example and the hourly-vs-per-bigha line.
- Notifications: `<kind>_season` texts when `params.mode == "season"`, plus `turn_recorded`; season notifications link to the bill.
- i18n: `billing.*`, `season.*`, `rules.r13…r17`, `error.billing_mode_locked|plot_area_missing|invalid_claim|bigha_rate_missing`, new `notif.*`, in both `bn.json` and `en.json`.
- Tests: `season.test.ts` (shared vectors) and `season-ui.test.ts` (server-rendered season bill card; farmer live view without the ৳ estimate in per-bigha mode, with it in hourly mode).

**Assumptions / deviations**
- No DOM test library is installed, so the component tests render with `react-dom/server` and a pre-filled query cache instead of adding jsdom.
- The hourly rate field stays on the pump form in per-bigha mode (the backend still requires it); its hint says it is not used while billing per bigha.
- `Segmented` gained an optional `disabled` prop.
- `outbox.test.ts` fixture gained `billing_mode: 'hourly'` (Live now always has it).

**How to verify**
- `npm test -- --run` → 51 passed (29 + 22). `npm run build` OK. `oxlint` → the same 15 warnings as before, no new ones.
- Headless Chrome on a seeded scratch DB, Bangla and English, 360 px and 1280 px: pump form, owner Season, owner and farmer season bill, owner Inbox, farmer Season, finished per-bigha booking, farmer ledger, rules. No horizontal overflow on any of them.

### Step 5 — Seed, demo, docs

**Done**
- `seed_demo`: Rahim's second pump **রহিমের পাম্প ২ (বোরো চুক্তি)** (`per_bigha`, ৳1500/bigha, 2 installments, same season and hours); Salma's **বোরো জমি** (66 decimal = 2 bigha, not her default plot) with a ৳3000 season plan, installment 1 (৳1500) accepted, ৳1000 paid by bKash, and two finished turns with pauses (91 min run / 25 min paused, 105 / 20 → 1.6 hours per bigha). Built through the real services under the travelling clock, like the rest of the demo. `--reset` also deletes season plans. The hourly demo is unchanged.
- `docs/demo-script.md`: 45-second "Per-bigha mode" segment (new per-bigha pump → Salma sees the season charge and books → owner confirms → season SMS → run record → `PANI NO <code> 30` → owner adjusts → ledger/season page).
- `README.md`: "Billing modes" paragraph, new endpoints, roadmap items from BIGHA_MODE section 10; SMS table notes the season `PANI NO`. `docs/api.md`: per-bigha additions. `docs/sms-commands.md`: season `PANI NO` and `PANI STOP`.

**Assumptions / deviations**
- `core/tests/test_seed_demo.py` counted bills, completed turns and bill SMS across the whole demo. Those three checks are now limited to the hourly pump (same expected values), and new checks cover the per-bigha block.
- The demo's per-bigha seed data uses Salma (`8801412000003`) as the spec says; Rahim's phone is `8801912000001`.
- Not deployed. The production database needs `python manage.py migrate` (four new migrations) after the next pull on the server.

**How to verify**
- `pytest -q` → 610 passed. Fresh DB: `migrate`, `seed_demo`, `seed_demo --reset` → "Season: … ৳3000 (2 installments)", Salma due ৳500 on the per-bigha pump and ৳100 on the hourly pump; `run_jobs` lists `issue_season_installments` and `close_finished_agreements`.
- Log in as Salma (`01412000003`) → **আরও → সিজন**; as Rahim → **আরও → সিজন**, **অনুরোধ**, the per-bigha pump's form.

## Fix — 5-digit OTP

- Live Applink sends 5-digit codes; the app assumed 6 (`TODO(applink)`). The code screen now has 5 boxes and the mock code is `12345` (was `123456`). Earlier notes in this file and MASTER_PROMPT still say 6 digits / `123456`; this replaces them.
