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
