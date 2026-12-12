# PaniPala — Master Build Prompt for Claude Code

> Version 1.0 · 12 Dec 2026 · Deadline: **14 Dec 2026, 11:59 PM BST (Asia/Dhaka)**
> Product spec: `PaniPala-proposal.md` (fair-billing rules R1–R12, SMS keywords, Owner Plan ৳50/month).
> Applink APIs used: **OTP, SMS, Subscription only.** No USSD. No CaaS.

---

## 0. How to use this file (for Alice)

1. Create an empty folder `panipala/`, put this file at `panipala/docs/MASTER_PROMPT.md` and the proposal at `panipala/docs/PaniPala-proposal.md`.
2. Open Claude Code in `panipala/` and send:
   > Read `docs/MASTER_PROMPT.md` completely. Then do **Phase 0 only**. Follow "Stop and report" at the end of the phase and wait for me.
3. Review what it reports (run the commands it lists, open the pages it lists). If OK, send:
   > Phase N approved. Read `docs/MASTER_PROMPT.md` section "Phase N+1" and `docs/PROGRESS.md`, then do Phase N+1 only.
   If not OK, tell it exactly what is wrong and say "fix this inside Phase N, then report again".
4. Between phases you may run `/clear` to free context. `CLAUDE.md` and `docs/PROGRESS.md` carry the memory forward.
5. For big phases (5, 6, 7, 11) you can ask it to "show me your plan first" (plan mode) before it writes code.
6. If you fall behind, use the **cut list** in section 12. Phases 0–7, 10, 13, 14 are the minimum for a working demo.
7. Never paste real Applink credentials into the chat. Put them only in `backend/.env` on your machine/server.

### Suggested schedule (Dhaka time)

| When | Phases |
|---|---|
| Sat 12 Dec (today) | 0, 1, 2, 3, 4, 5 |
| Sun 13 Dec | 6, 7, 8, 9, 10 |
| Mon 14 Dec, morning | 11, 12, 13 |
| Mon 14 Dec, afternoon | 14 (deploy), record demo video, finalise proposal PDF |
| Mon 14 Dec, before 11:59 PM | Submit. Phase 15 only if Applink credentials arrive. |

---

## 1. Instructions to Claude Code (read every time)

You are building **PaniPala** in phases. Obey these rules strictly:

1. **One phase at a time.** Do only the phase you were asked to do. Do not start the next phase. Do not "improve" earlier phases unless the phase says so or Alice asks.
2. **Only touch the files the phase allows.** If you must touch another file, stop and ask first.
3. **Do not invent.** Model names, field names, endpoint paths, status values, env var names and folder names in this document are the contract. Use them exactly. If something you need is not specified, choose the simplest option, write it under "Assumptions" in your report, and keep going. If it is a product decision (changes what users see or how money is computed), stop and ask.
4. **Applink:** never invent Applink request/response fields. Use only section 8. Anything marked `TODO(applink)` stays a TODO with a code comment `# TODO(applink): ...`.
5. **Versions:** do not hand-write library versions from memory. Install with `pip install <pkg>` / `npm install <pkg>` and then pin what was installed (`pip freeze` subset into `requirements.txt`; `package.json` from npm).
6. **Tests and checks must pass** at the end of every phase: `cd backend && pytest -q` and `cd frontend && npm run build && npm test -- --run`. Report the real output summary (counts), never claim a pass you did not see.
7. **Commit** at the end of each phase: `git add -A && git commit -m "phase N: <short title>"`. Never commit `.env`, `db.sqlite3`, `node_modules`, `dist`.
8. **Update `docs/PROGRESS.md`** at the end of each phase (what was done, assumptions, known gaps, how to verify).
9. **Stop and report** using the format in section 11, then wait.

---

## 2. Product in one page

PaniPala (পানি পালা, "water turn") is a Bangla-first PWA for shallow irrigation pumps in Bangladesh.

- **Pump owner**: registers a pump with an hourly rate and daily slots, accepts/removes bookings, runs each turn with **Start / Pause / Resume / Stop**, sees bills, resolves disputes, records cash/bKash payments, sees a dues board, and pays a **৳50/month Owner Plan** through Applink Subscription.
- **Farmer**: logs in with OTP, adds plots, books a free slot from a calendar, watches the turn live (polling), **Accepts or Disputes** each bill (`billed minutes × hourly rate`), sees a season ledger. Free for farmers.
- **No internet**: two-way SMS keywords (`PANI ...`) and an offline PWA cache with a queue of actions.
- **Admin**: a simple admin panel in the React app (stats, users, pumps, SMS log, audit log) plus Django admin.
- **Payments for water** happen outside the app (cash or bKash). Only the owner can mark money as received.
- **One phone number = one role** (farmer OR owner OR admin). Never both.

### Fair-billing rules (implement exactly)

| # | Rule | Exact behaviour in code |
|---|---|---|
| R1 | Bill only run time | `billed_minutes = run_seconds // 60`. Paused time never billed. Round down. |
| R2 | Amount | `amount_taka = (billed_minutes * rate_taka_per_hour + 30) // 60` (integer half-up). 90 min × ৳100 = ৳150. |
| R3 | Price lock | `Booking.locked_rate` = `Pump.hourly_rate` at the moment the owner confirms. Later rate edits only affect new confirmations. |
| R4 | Pause with reason | Pause requires `reason` ∈ `power_cut, pump_fault, farmer_request, other`. Every event timestamped and visible to both sides. |
| R5 | Make-up time | `makeup_seconds = min(total_paused_seconds, 3600)`; `expected_end = slot_end + makeup_seconds`. If **one continuous pause exceeds 60 min**, the jobs runner stops the turn (actor = system), the bill covers minutes run, and the farmer gets priority on their next request at this pump (see 6.4). When a pause/resume/stop moves the next farmer's estimated start by ≥ 5 min, notify that farmer. |
| R6 | Forgotten timer | If status is `running` and `now > expected_end + 30 min`, alert the owner once (in-app + SMS). Farmer's live view shows the overrun minutes. |
| R7 | Farmer confirms | Bill `pending` → reminder at 24 h → `auto_accepted` at 72 h (labelled in both ledgers). |
| R8 | Dispute | Farmer disputes with `claimed_minutes` (0 ≤ claimed < billed_minutes) and `reason`. Owner chooses **adjust** (bill re-computed with claimed minutes, status `adjusted`, final) or **keep** (status `kept`, note required). `disputed` and `kept` bills are excluded from agreed dues. Farmer may later accept a `kept` bill → `accepted`. |
| R9 | No-show | Owner may mark `no_show` on a `confirmed` booking when `now ≥ slot_start + 15 min`. Nothing billed. |
| R10 | Removal | Owner may remove a `requested`/`confirmed` booking before Start with a required reason. Nothing billed. Farmer notified. |
| R11 | Payments | Owner-recorded payments are `confirmed`. Farmer "I paid" notes are `farmer_claimed` until the owner confirms or rejects. |
| R12 | Consent | Only users who verified their number by OTP exist in the system (`otp_verified_at` not null), so only they can be booked/billed. |

---

## 3. Architecture and stack (binding decisions)

| Layer | Choice |
|---|---|
| Backend | Python 3.12, Django 5.2 LTS, Django REST Framework, `djangorestframework-simplejwt`, `django-cors-headers`, `dj-database-url`, `python-dotenv`, `whitenoise`, `gunicorn`, `requests`, `psycopg[binary]` |
| Backend tests | `pytest`, `pytest-django`, `time-machine` (for frozen time) |
| DB | SQLite locally (`DATABASE_URL=sqlite:///db.sqlite3`), Postgres on Neon in deploy (`DATABASE_URL=postgres://...?sslmode=require`) |
| Jobs | No Celery/Redis. One management command `python manage.py run_jobs` (one pass) and `run_jobs --loop 60` (every 60 s). Also callable from a dev endpoint. All jobs idempotent. |
| Frontend | React + Vite + TypeScript, Tailwind CSS **v4** via `@tailwindcss/vite` (CSS-first config, `@import "tailwindcss";` — do not create a v3 `tailwind.config.js`), React Router, TanStack Query, `react-i18next`, `vite-plugin-pwa` (Workbox), `dexie` (IndexedDB), `@fontsource/noto-sans-bengali` (self-hosted font for offline) |
| Frontend tests | `vitest` |
| Live updates | Polling every 5 s (`VITE_POLL_MS=5000`) on live turn and owner "today" screens only, only while the tab is visible. No WebSocket. |
| Auth | Applink OTP → JWT (access 30 min, refresh 7 days, rotate refresh). Tokens stored in `localStorage`. |
| Time | `TIME_ZONE="Asia/Dhaka"`, `USE_TZ=True`. API sends ISO 8601 with offset (`2026-12-12T06:02:00+06:00`), dates as `YYYY-MM-DD`, times of day as `HH:MM`. |
| Money | Integer taka everywhere (`*_taka` / `hourly_rate` as `PositiveIntegerField`). No floats, no Decimal. |
| Phone | Stored as `8801XXXXXXXXX` (13 digits). Applink format `tel:8801XXXXXXXXX`. |
| Hosting | Frontend Vercel, DB Neon, backend host-agnostic (Gunicorn; Dockerfile + Procfile; DigitalOcean + Nginx + Let's Encrypt guide). Applink whitelists one static outbound IP. |

### 3.1 Monorepo layout (create exactly this; add files only inside these folders)

```
panipala/
  CLAUDE.md
  README.md
  .gitignore
  .github/workflows/ci.yml            (phase 13)
  docs/
    MASTER_PROMPT.md                  (this file)
    PaniPala-proposal.md
    PROGRESS.md
    api.md                            (API contract, section 7, kept in sync)
    applink.md                        (section 8 + findings)
    sms-commands.md                   (section 9)
    demo-script.md                    (phase 13)
    deploy.md                         (phase 14)
  shared/
    billing_cases.json                (test vectors used by backend AND frontend)
  backend/
    manage.py
    requirements.txt
    pytest.ini
    .env.example
    Dockerfile  Procfile  gunicorn.conf.py   (phase 14)
    config/  __init__.py settings.py urls.py wsgi.py asgi.py
    apps/
      core/           utils (phone.py, money.py, timeutil.py, codes.py), permissions.py, exceptions.py, models.py (AuditLog), audit.py, management/commands/run_jobs.py, jobs.py, views.py (health, dev tools)
      accounts/       models.py (User, OtpRequest), services.py, serializers.py, views.py, urls.py, admin.py, tests/
      pumps/          models.py (Pump, Plot), services.py, slots.py, serializers.py, views.py, urls.py, admin.py, tests/
      bookings/       models.py (Booking, TurnEvent), state.py (state machine), services.py, live.py, serializers.py, views.py, urls.py, admin.py, tests/
      billing/        engine.py (pure), models.py (Bill, Payment), services.py, ledger.py, serializers.py, views.py, urls.py, admin.py, tests/
      notifications/  models.py (Notification), templates.py (SMS + kinds), services.py (notify), serializers.py, views.py, urls.py, tests/
      applink/        client.py (get_client), base.py, mock.py, live.py, models.py (SmsMessage, ApplinkCallLog), webhooks.py, urls.py, admin.py, tests/
      smsbot/         parser.py, handlers.py, tests/
      subscriptions/  models.py (Subscription), services.py, serializers.py, views.py, urls.py, admin.py, tests/
      dashboard/      views.py, urls.py (farmer, owner, admin-panel APIs), tests/
  frontend/
    index.html  vite.config.ts  tsconfig*.json  package.json  vercel.json  .env.example
    public/icons/   (PWA icons 192, 512, maskable)
    src/
      main.tsx  App.tsx  routes.tsx  index.css
      api/        client.ts (fetch + JWT refresh), types.ts (mirror of section 7), endpoints.ts
      auth/       AuthContext.tsx, RequireRole.tsx
      offline/    db.ts (Dexie), outbox.ts, sync.ts, persister.ts
      i18n/       index.ts, bn.json, en.json, format.ts (Bangla numerals, dates, taka)
      lib/        billing.ts (port of engine.py), time.ts, phone.ts
      components/ layout/ (AppShell, BottomNav, Sidebar, TopBar), ui/ (Button, Card, Badge, Input, Select, Modal, EmptyState, Spinner, Toast),
                  TurnTimer.tsx, SlotGrid.tsx, BillCard.tsx, EventLog.tsx, OfflineBanner.tsx, LanguageToggle.tsx
      pages/
        auth/     Login.tsx, Otp.tsx, Register.tsx
        farmer/   Home.tsx, Plots.tsx, Book.tsx, Bookings.tsx, BookingDetail.tsx, Bills.tsx, BillDetail.tsx, Ledger.tsx
        owner/    Home.tsx, PumpForm.tsx, Inbox.tsx, Today.tsx, TurnControl.tsx, Bills.tsx, BillDetail.tsx, Dues.tsx, Payments.tsx, Subscription.tsx
        admin/    Dashboard.tsx, Users.tsx, Pumps.tsx, SmsLog.tsx, Audit.tsx
        dev/      SmsInbox.tsx
        Notifications.tsx, Settings.tsx, NotFound.tsx
      test/       billing.test.ts, phone.test.ts, outbox.test.ts
```

### 3.2 Backend architecture rules

- **All writes go through `services.py` functions** (e.g. `bookings.services.confirm_booking(booking, actor)`). Views only validate input, call a service, and serialize. Services run in `transaction.atomic()`, write the `AuditLog`, and call `notifications.services.notify(...)`.
- The **state machine** lives only in `bookings/state.py`. No other code assigns `booking.status` directly.
- The **billing engine** (`billing/engine.py`) is pure Python (no Django imports, no DB, no `now()`); it takes events and returns numbers.
- `select_for_update()` on the booking row inside turn-event and confirm services (Postgres); harmless on SQLite.
- Errors: raise `core.exceptions.DomainError(code, message, status=400|403|404|409|429)`; a custom DRF exception handler returns `{"error": {"code": "...", "message": "...", "fields": {...}}}`. Validation errors use code `validation_error` with `fields`.

### 3.3 Environment variables

`backend/.env.example` (exact keys):

```
DJANGO_SECRET_KEY=change-me
DJANGO_DEBUG=1
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DATABASE_URL=sqlite:///db.sqlite3
CORS_ALLOWED_ORIGINS=http://localhost:5173
CSRF_TRUSTED_ORIGINS=http://localhost:5173
FRONTEND_URL=http://localhost:5173
JWT_ACCESS_MINUTES=30
JWT_REFRESH_DAYS=7

APPLINK_MODE=mock
APPLINK_BASE_URL=https://api.applink.com.bd
APPLINK_APP_ID=
APPLINK_PASSWORD=
APPLINK_OTP_APP_ID=
APPLINK_OTP_PASSWORD=
APPLINK_SMS_SOURCE_ADDRESS=
APPLINK_TEL_PLUS=0
APPLINK_WEBHOOK_SECRET=change-me
APPLINK_ALLOWED_IPS=
APPLINK_TIMEOUT_SECONDS=10
MOCK_SUBSCRIPTION_AUTO_CONFIRM=1

SMS_ENABLED=1
SMS_KEYWORD=PANI
SMS_KEYWORD_REQUIRED=1
SMS_FORCE_ENGLISH=0
SUBSCRIPTION_REQUIRED=1
OWNER_PLAN_PRICE_TAKA=50
DEV_TOOLS_ENABLED=1
DEMO_ADMIN_PASSWORD=change-me
```

- `APPLINK_OTP_APP_ID/PASSWORD` default to `APPLINK_APP_ID/PASSWORD` when empty (lets us use a separate Applink app for login, see risk in 8.5).
- `APPLINK_TEL_PLUS=1` sends `tel:+8801...` instead of `tel:8801...`.
- `DEV_TOOLS_ENABLED=1` exposes `/api/dev/*` and the React "SMS inbox". Must be `0` in production unless `APPLINK_MODE=mock` (the hosted demo may keep it on in mock mode).

`frontend/.env.example`:

```
VITE_API_BASE_URL=http://localhost:8000
VITE_POLL_MS=5000
VITE_DEV_TOOLS=1
```

---

## 4. Data model (exact)

All models have `id` (BigAutoField) and `created_at = DateTimeField(auto_now_add=True)` unless noted. Use `TextChoices` for every choice field with exactly these values.

### 4.1 `accounts.User` (custom user, set `AUTH_USER_MODEL = "accounts.User"` in Phase 1 before the first migrate)

| Field | Type | Notes |
|---|---|---|
| phone | CharField(13, unique) | `USERNAME_FIELD`; normalized `8801XXXXXXXXX` |
| role | CharField | `farmer`, `owner`, `admin` |
| name | CharField(80) | |
| language | CharField(2) | `bn` (default), `en` |
| is_banglalink | BooleanField | computed on save from prefix (`019`, `014`) |
| otp_verified_at | DateTimeField(null) | set on every successful OTP verify (R12) |
| last_seen_at | DateTimeField(null) | updated by middleware at most once per 5 min |
| is_active | BooleanField(default True) | |
| is_staff | BooleanField(default False) | True only for `admin` |
| date_joined | DateTimeField(default now) | |

Manager: `create_user(phone, role, name, ...)`, `create_superuser(phone, password, ...)` → role `admin`, is_staff, is_superuser. Password is unusable for farmers/owners.

### 4.2 `accounts.OtpRequest`

| Field | Type | Notes |
|---|---|---|
| phone | CharField(13, db_index) | |
| reference_no | CharField(64) | from Applink (mock: `MOCK-<uuid4hex>`) |
| expires_at | DateTimeField | created + 5 min |
| attempts | PositiveSmallIntegerField(0) | max 5 |
| verified_at | DateTimeField(null) | |
| ip | GenericIPAddressField(null) | |
| applink_subscription_status | CharField(20, blank) | value returned by verify (`INITIAL`/`REGISTERED`), stored for the risk in 8.5 |

### 4.3 `pumps.Pump`

| Field | Type | Notes |
|---|---|---|
| owner | FK User (role owner), related_name `pumps` | |
| name | CharField(80) | |
| village, upazila, district | CharField(60) | district blank allowed |
| power_source | CharField | `electric`, `diesel` |
| hourly_rate | PositiveIntegerField | taka per hour, 1–2000 |
| slot_minutes | PositiveSmallIntegerField | one of 60, 90, 120, 180; default 120 |
| open_time, close_time | TimeField | default 06:00, 18:00; `close > open`; `(close-open) >= slot_minutes` |
| season_start, season_end | DateField | `end >= start` |
| is_active | BooleanField(True) | |

`pump.slot_count = (close-open in minutes) // slot_minutes`. Slots are **computed, never stored**: slot `n` (1-based) starts at `open_time + (n-1)*slot_minutes`. Slots never cross midnight.

### 4.4 `pumps.Plot`

| Field | Type | Notes |
|---|---|---|
| farmer | FK User (role farmer), related_name `plots` | |
| pump | FK Pump(null) | "nearest pump" |
| name | CharField(60) | |
| area_decimal | PositiveIntegerField | 1 bigha = 33 decimal (UI accepts bigha or decimal, stores decimal) |
| is_default | BooleanField | exactly one default per farmer (service enforces) |

Plot number for SMS = 1-based index of the farmer's plots ordered by `id`.

### 4.5 `bookings.Booking`

| Field | Type | Notes |
|---|---|---|
| code | CharField(4, unique) | see 4.10 |
| pump | FK Pump | |
| farmer | FK User | |
| plot | FK Plot | must belong to farmer |
| date | DateField | |
| slot_no | PositiveSmallIntegerField | 1..slot_count |
| slot_start, slot_end | DateTimeField | computed at creation (aware, Asia/Dhaka) |
| status | CharField | `requested`, `confirmed`, `running`, `paused`, `completed`, `cancelled`, `removed`, `no_show` |
| locked_rate | PositiveIntegerField(null) | set on confirm (R3) |
| removal_reason | CharField(200, blank) | |
| source | CharField | `app`, `sms` |
| is_priority | BooleanField(False) | R5 priority |
| priority_used_by | OneToOne Booking(null) | on the auto-stopped booking, points to the request that used the priority |
| started_at, ended_at | DateTimeField(null) | effective times of start/stop |
| next_alert_sent_at, shift_alert_start | DateTimeField(null) | job idempotency; last notified estimated start |
| overrun_alert_sent_at | DateTimeField(null) | |
| auto_stopped | BooleanField(False) | R5 |
| updated_at | DateTimeField(auto_now) | |

Constraint: `UniqueConstraint(fields=["pump","date","slot_no"], condition=Q(status__in=["requested","confirmed","running","paused","completed"]), name="uniq_active_slot")`.
Active statuses (hold a slot): `requested, confirmed, running, paused, completed`.

### 4.6 `bookings.TurnEvent`

| Field | Type | Notes |
|---|---|---|
| booking | FK Booking, related_name `events` | |
| type | CharField | `start`, `pause`, `resume`, `stop` |
| reason | CharField(blank) | pause only: `power_cut`, `pump_fault`, `farmer_request`, `other`; stop by system: `auto_pause_limit` |
| note | CharField(200, blank) | |
| device_time | DateTimeField(null) | sent by client |
| server_time | DateTimeField(auto_now_add) | |
| effective_time | DateTimeField | used for billing (see 6.3) |
| actor | FK User(null) | null = system |
| source | CharField | `app`, `sms`, `offline_sync`, `system` |
| client_uuid | UUIDField(null, unique) | idempotency |
| clock_flag | BooleanField(False) | `abs(device_time - server_time) > 12 h` |

Append-only (no update/delete in admin or API).

### 4.7 `billing.Bill`

| Field | Type | Notes |
|---|---|---|
| code | CharField(4, unique) | |
| booking | OneToOne Booking, related_name `bill` | |
| pump, farmer | FK | denormalized for queries |
| run_seconds, paused_seconds | PositiveIntegerField | from engine |
| billed_minutes | PositiveIntegerField | current (after adjust) |
| original_minutes | PositiveIntegerField | engine result, never changed |
| rate | PositiveIntegerField | = booking.locked_rate |
| amount_taka | PositiveIntegerField | current |
| original_amount_taka | PositiveIntegerField | |
| status | CharField | `pending`, `accepted`, `auto_accepted`, `disputed`, `adjusted`, `kept` |
| claimed_minutes | PositiveIntegerField(null) | R8 |
| dispute_reason | CharField(200, blank) | |
| owner_note | CharField(200, blank) | |
| issued_at | DateTimeField | |
| responded_at | DateTimeField(null) | |
| reminder_sent_at | DateTimeField(null) | R7 |
| clock_flag | BooleanField(False) | any event flagged |

Groups: **agreed** = `accepted, auto_accepted, adjusted`; **pending** = `pending`; **in dispute** = `disputed, kept`.

### 4.8 `billing.Payment`

| Field | Type | Notes |
|---|---|---|
| pump, farmer | FK | |
| amount_taka | PositiveIntegerField | ≥ 1 |
| method | CharField | `cash`, `bkash` |
| bkash_trx_id | CharField(30, blank) | |
| status | CharField | `confirmed`, `farmer_claimed`, `rejected` |
| recorded_by | FK User | |
| note | CharField(200, blank) | |
| confirmed_at | DateTimeField(null) | |
| client_uuid | UUIDField(null, unique) | |

### 4.9 Other models

- `notifications.Notification`: `user` FK, `kind` CharField(40), `params` JSONField(default dict), `read_at` DateTimeField(null). The frontend renders text from i18n key `notif.<kind>` with `params`.
- `subscriptions.Subscription`: `owner` OneToOne User, `status` (`UNREGISTERED` default, `PENDING`, `REGISTERED`), `frequency` CharField(blank), `last_charged_date` CharField(blank), `last_charged_amount` CharField(blank), `last_notified_at` DateTimeField(null), `last_payload` JSONField(default dict), `updated_at` auto_now.
- `applink.SmsMessage`: `direction` (`in`,`out`), `phone`, `body` TextField, `status` (`queued`,`sent`,`failed`,`received`), `delivery_status` CharField(blank) (Applink values: `DELIVERED, EXPIRED, DELETED, UNDELIVERABLE, ACCEPTED, UNKNOWN, REJECTED`), `applink_request_id`, `applink_message_id` CharField(blank, db_index), `error` CharField(blank), `retries` SmallInt(0), `mode` (`mock`,`live`), `kind` CharField(40, blank), `user` FK(null).
- `applink.ApplinkCallLog`: `endpoint`, `mode`, `request_json` (password replaced by `"***"`), `response_json`, `http_status` (null), `status_code` CharField(blank, e.g. `S1000`), `duration_ms`, `error` (blank), `direction` (`outbound`,`inbound`).
- `core.AuditLog`: `actor` FK User(null), `action` CharField(60) (e.g. `booking.confirm`), `object_type`, `object_id`, `before` JSON, `after` JSON, `source` (`app`,`sms`,`offline_sync`,`system`,`admin`), `ip` (null). Append-only.

### 4.10 Codes

`core/codes.py`: alphabet `ABCDEFGHJKMNPQRSTUVWXYZ23456789` (no 0/O/1/I/L), length 4, `secrets.choice`, retry until unique in that model. Booking codes and bill codes are separate tables; SMS commands know which to look up.

### 4.11 Phone normalization (`core/phone.py`)

`normalize_phone(raw) -> str`: strip spaces, `-`, `(`, `)`; strip leading `tel:`; strip leading `+`; convert Bangla digits ০-৯ to 0-9; if starts with `01` and length 11 → prefix `88`; must match `^8801[3-9]\d{8}$` else raise `DomainError("invalid_phone")`.
`is_banglalink(phone)` → `phone[3:5] in ("19","14")`. `to_applink(phone)` → `"tel:" + ("+" if APPLINK_TEL_PLUS else "") + phone`. `from_applink(addr)` → `normalize_phone(addr)`.
Non-Banglalink numbers are **allowed in mock mode** but the OTP request response sets `warning: "non_banglalink"` and the UI shows: "Applink works only with Banglalink (019/014) numbers." In live mode they are still allowed to try (Applink will reject).

---

## 5. Turn state machine (`bookings/state.py`)

| From | Action | To | Actor | Preconditions (else `DomainError`, HTTP 409 `invalid_transition` unless stated) |
|---|---|---|---|---|
| (new) | `create` | `requested` | farmer | plot belongs to farmer; pump `is_active`; owner plan active (6.6); `date` in `[today, today+14]` and inside season; `slot_no` valid; slot free (`slot_taken`); `slot_start > now` |
| requested | `confirm` | confirmed | owner of pump | sets `locked_rate` (R3) |
| requested, confirmed | `remove` | removed | owner | `reason` non-empty (R10) |
| requested, confirmed | `cancel` | cancelled | farmer | `now <= slot_start - 2h` (`too_late_to_cancel`) |
| confirmed | `no_show` | no_show | owner | `now >= slot_start + 15 min` (`too_early_for_no_show`) (R9) |
| confirmed | `start` | running | owner | `date == today`; `now >= slot_start - 30 min` (`too_early_to_start`); owner plan active; no other booking of this pump in `running/paused` (`pump_busy`) |
| running | `pause` | paused | owner | `reason` required (R4) |
| paused | `resume` | running | owner | |
| running, paused | `stop` | completed | owner, or system (R5) | creates Bill in same transaction |

`transition(booking, action, actor, **data)` is the only entry point; it validates, sets status, sets `started_at/ended_at`, writes `TurnEvent` (for start/pause/resume/stop), writes `AuditLog`, then the caller notifies. Terminal statuses: `completed, cancelled, removed, no_show`. After subscription lapses, `pause/resume/stop` remain allowed for a running turn (never trap a turn), `create/confirm/start` are blocked (`plan_inactive`, HTTP 403).

"Paid" is **not** a booking status: whether a bill is paid is derived in the ledger (6.5).

---

## 6. Business logic details

### 6.1 Billing engine (`billing/engine.py`, pure)

```python
@dataclass(frozen=True)
class Ev:  type: str; at: datetime; reason: str = ""

@dataclass(frozen=True)
class BillCalc:
    run_seconds: int; paused_seconds: int; billed_minutes: int; amount_taka: int
    runs: list[tuple[datetime, datetime]]; pauses: list[tuple[datetime, datetime, str]]

def compute_bill(events: list[Ev], rate: int) -> BillCalc           # events must start with start and end with stop
def amount_for(minutes: int, rate: int) -> int                      # (minutes*rate + 30)//60
def live_state(events, now, slot_start, slot_end) -> dict           # keys below
```

`live_state` returns: `status` (`not_started|running|paused|stopped`), `run_seconds`, `paused_seconds`, `current_pause_seconds`, `makeup_seconds = min(paused_seconds, 3600)`, `expected_end = slot_end + makeup_seconds`, `overrun_seconds = max(0, now - expected_end)` while running/paused else 0, `pause_limit_exceeded = current_pause_seconds > 3600`.
Invalid sequences raise `ValueError` (e.g. resume without pause, two starts).

Test vectors in `shared/billing_cases.json` (array of `{name, rate, events:[{type, at, reason?}], expect:{run_seconds, paused_seconds, billed_minutes, amount_taka}}`). Must include at least:

| name | events (Dhaka time, same day) | rate | expect min / ৳ |
|---|---|---|---|
| karim_power_cut | start 06:02, pause 06:47 power_cut, resume 07:22, stop 08:07 | 100 | 90 / 150 |
| no_pause | start 06:00:00, stop 07:59:59 | 100 | 119 / 198 |
| half_up | start 10:00, stop 10:07 | 90 | 7 / 11 |
| two_pauses | start 06:00, pause 06:30, resume 06:40, pause 07:00, resume 07:20, stop 08:00 | 120 | 90 / 180 |
| stop_while_paused | start 06:00, pause 06:45, stop 07:30 | 100 | 45 / 75 |
| zero | start 06:00, stop 06:00:30 | 100 | 0 / 0 |

The frontend `lib/billing.ts` ports `compute_bill`, `amount_for`, `live_state` and runs the same JSON in vitest.

### 6.2 Slots (`pumps/slots.py`)

`slots_for(pump, date, viewer) -> list[{slot_no, start "HH:MM", end "HH:MM", state}]` where `state` ∈ `free`, `taken`, `mine`, `past` (`slot_start <= now`), `closed` (date outside season). Farmers never see other farmers' names in slots.

### 6.3 Turn events and offline sync

- Client sends `device_time` and `client_uuid` with each event. If `client_uuid` already exists → return the current booking state with `"duplicate": true` (HTTP 200), do nothing.
- `effective_time = device_time` if provided, but clamped to `server_time` if `device_time > server_time + 2 min`; if no device_time, `effective_time = server_time`.
- `effective_time` must be `>=` the previous event's `effective_time` for this booking, else 409 `out_of_order`.
- `clock_flag = abs(device_time - server_time) > 12h`; if any event is flagged, `Bill.clock_flag = True` and the bill UI shows a warning.
- On `stop`: run `compute_bill` over events by `effective_time`, create `Bill(status=pending, issued_at=now)`, notify farmer (`bill_issued`, SMS), and notify the next confirmed booking of that pump today (`turn_next`) if its `next_alert_sent_at` is null.
- On `pause`/`resume`/`stop`: compute the next confirmed booking's estimated start = `max(next.slot_start, this.expected_end)` (for stop: `max(next.slot_start, now)`); if it differs from `next.shift_alert_start or next.slot_start` by ≥ 5 min, notify `turn_shifted` (SMS) and store it.

### 6.4 Priority (R5)

When the jobs runner auto-stops a booking (`auto_stopped=True`), the farmer's **next** `create` at that pump within 7 days gets `is_priority=True` and the auto-stopped booking's `priority_used_by` points to it. Owner inbox lists priority requests first with a badge.

### 6.5 Ledger (`billing/ledger.py`) — never stored, always computed

For a (pump, farmer) pair:
- `agreed_taka` = Σ amount of agreed bills; `pending_taka`; `disputed_taka` (disputed + kept);
- `paid_taka` = Σ confirmed payments; `claimed_taka` = Σ farmer_claimed payments;
- `balance_taka = agreed_taka - paid_taka` (can be negative = advance);
- `entries`: bills and payments merged, newest first, each with date, type, amount, status;
- per-bill `is_paid`: allocate `paid_taka` FIFO over agreed bills ordered by `issued_at`; a bill is paid when fully covered.
- `oldest_unpaid_date`: issue date of the oldest agreed bill not fully paid.
Dues board (owner) = one row per farmer with balance > 0 or pending/disputed > 0, sorted by `oldest_unpaid_date` ascending.

### 6.6 Owner plan gate

`owner_plan_active(owner) = (not SUBSCRIPTION_REQUIRED) or owner.subscription.status == "REGISTERED"`. Pumps of inactive owners are shown to farmers with a "paused" label and cannot be booked. Farmers keep full read access to their bills and ledger.

### 6.7 Notifications (`notifications/services.py`)

`notify(user, kind, params, sms: bool)` creates a `Notification` and, if `sms` and `SMS_ENABLED`, sends an SMS rendered from `templates.py` in `user.language` (or English if `SMS_FORCE_ENGLISH`). SMS failures never fail the request: the `SmsMessage` is saved with `status=failed` and the jobs runner retries up to 3 times.

Kinds and SMS policy (exact keys):

| kind | to | SMS? |
|---|---|---|
| `booking_requested` | owner | no (in-app only) |
| `booking_confirmed` | farmer | only if farmer `last_seen_at` is null or older than 24 h |
| `booking_removed` | farmer | yes |
| `booking_cancelled` | owner | no |
| `turn_next` | farmer | yes |
| `turn_shifted` | farmer | yes |
| `turn_no_show` | farmer | yes |
| `bill_issued` | farmer | yes |
| `bill_reminder` | farmer | yes |
| `bill_auto_accepted` | farmer + owner | no |
| `bill_disputed` | owner | yes |
| `bill_resolved` | farmer | yes |
| `payment_recorded` | farmer | yes |
| `payment_claimed` | owner | no |
| `dues_reminder` | farmer | yes |
| `overrun_alert` | owner | yes |
| `plan_status` | owner | no |

SMS templates (Bangla, keep ≤ 2 Unicode segments ≈ 134 chars; use ASCII digits and ASCII codes so people can reply). English versions are equivalent and short.

```
bill_issued.bn:   PaniPala বিল {code}: {minutes} মিনিট x {rate}৳/ঘণ্টা = {amount}৳ (বিরতি {paused} মি. বাদ)। মানলে: PANI OK {code} । আপত্তি: PANI NO {code} <মিনিট>
bill_issued.en:   PaniPala bill {code}: {minutes} min x Tk{rate}/h = Tk{amount} (paused {paused} min not billed). Reply PANI OK {code} or PANI NO {code} <minutes>
turn_next.bn:     PaniPala: আপনার পালা {start}-এ, পাম্প {pump}। বুকিং {booking_code}
turn_shifted.bn:  PaniPala: বিরতির কারণে আপনার পালা আনুমানিক {start}-এ শুরু হবে।
booking_confirmed.bn: PaniPala: {date} {start}-{end} পালা নিশ্চিত। দর {rate}৳/ঘণ্টা। বুকিং {booking_code}
booking_removed.bn:   PaniPala: {date} স্লট {slot} বাতিল করেছেন মালিক। কারণ: {reason}
turn_no_show.bn:  PaniPala: {date} {start}-এর পালায় আপনি আসেননি, স্লট বাতিল। কোনো বিল নেই।
bill_reminder.bn: PaniPala: বিল {code} ({amount}৳) এখনো মানেননি। ৭২ ঘণ্টা পর স্বয়ংক্রিয়ভাবে গৃহীত হবে।
bill_disputed.bn: PaniPala: {farmer} বিল {code}-এ আপত্তি দিয়েছেন: {claimed} মিনিট। অ্যাপে দেখুন।
bill_resolved.bn: PaniPala: বিল {code} এখন {minutes} মিনিট = {amount}৳ ({result})।
payment_recorded.bn: PaniPala: {amount}৳ ({method}) জমা হয়েছে। বাকি {balance}৳।
dues_reminder.bn: PaniPala: {pump} পাম্পে আপনার বাকি {balance}৳। দয়া করে পরিশোধ করুন।
overrun_alert.bn: PaniPala: {farmer}-এর পালা নির্ধারিত সময়ের {minutes} মিনিট বেশি চলছে। থামাতে ভুলবেন না।
```

Write the matching `.en` strings and the SMS-command replies (section 9) the same way. Dates in SMS: `12 Dec` style (`d MMM`, English month abbreviations even in Bangla to keep it short); times `HH:MM` 24 h.

### 6.8 Jobs (`core/jobs.py`, run by `run_jobs`)

Each job is a function, idempotent, safe to run every minute:

1. `send_next_turn_alerts`: confirmed bookings today with `slot_start - 15 min <= now < slot_start + 15 min` and `next_alert_sent_at is null` → `turn_next`.
2. `enforce_pause_limit`: paused bookings whose current pause > 60 min → system `stop` with reason `auto_pause_limit`, `auto_stopped=True` (R5).
3. `send_overrun_alerts`: running bookings with `now > expected_end + 30 min` and `overrun_alert_sent_at is null` → `overrun_alert` (R6).
4. `bill_reminders`: pending bills with `issued_at <= now - 24h` and `reminder_sent_at is null` → `bill_reminder` (R7).
5. `auto_accept_bills`: pending bills with `issued_at <= now - 72h` → `auto_accepted` (R7), audit actor null, source `system`.
6. `retry_failed_sms`: `SmsMessage(status=failed, retries<3)` → resend.

`run_jobs` prints one line per job with the count affected.

---

## 7. API contract (base `/api/`, JSON, JWT `Authorization: Bearer <access>`)

Conventions: list endpoints return `{"results": [...]}` (no pagination except admin lists: `?page=` with `{"results", "count", "next", "previous"}`, page size 50). Datetimes ISO 8601 with `+06:00`. Error shape in 3.2. Roles: F = farmer, O = owner, A = admin, P = public.

### 7.1 Shapes (serializers must produce exactly these keys)

```
User      {id, phone, role, name, language, is_banglalink}
UserMini  {id, name, phone}                      // phone shown to owners/admin; farmers see owner phone too
Pump      {id, name, village, upazila, district, power_source, hourly_rate, slot_minutes, open_time, close_time,
           season_start, season_end, is_active, slot_count, owner: UserMini, plan_active}
Plot      {id, name, area_decimal, pump_id, pump_name, is_default, number}
Slot      {slot_no, start, end, state}
Booking   {id, code, pump: {id, name}, farmer: UserMini, plot: {id, name, area_decimal}, date, slot_no,
           slot_start, slot_end, status, locked_rate, removal_reason, source, is_priority, started_at, ended_at,
           bill_id, created_at}
TurnEvent {id, type, reason, note, effective_time, source, clock_flag, actor_name}
Live      {booking_id, status, server_time, run_seconds, paused_seconds, current_pause_seconds, makeup_seconds,
           expected_end, overrun_seconds, queue_position, events: TurnEvent[], locked_rate, estimated_amount_taka}
Bill      {id, code, booking_id, booking_code, pump: {id, name}, farmer: UserMini, date, slot_no, run_seconds,
           paused_seconds, billed_minutes, original_minutes, rate, amount_taka, original_amount_taka, status,
           claimed_minutes, dispute_reason, owner_note, issued_at, responded_at, clock_flag, is_paid,
           auto_accept_at, events: TurnEvent[]}
Payment   {id, pump: {id, name}, farmer: UserMini, amount_taka, method, bkash_trx_id, status, note,
           recorded_by_name, created_at, confirmed_at}
LedgerRow {pump: {id, name}, farmer: UserMini, agreed_taka, pending_taka, disputed_taka, paid_taka, claimed_taka,
           balance_taka, oldest_unpaid_date}
Notification {id, kind, params, read_at, created_at}
Subscription {status, frequency, last_charged_date, last_charged_amount, last_notified_at, price_taka}
```

`queue_position`: number of bookings of the same pump and date with smaller `slot_no` in `confirmed/running/paused` (0 = it's your turn or running). `estimated_amount_taka = amount_for(run_seconds//60, locked_rate)`.

### 7.2 Endpoints

| Method & path | Role | Body / query | Success response |
|---|---|---|---|
| GET `health` | P | | `{status:"ok", applink_mode, time}` |
| POST `auth/otp/request` | P | `{phone}` | `{request_id, expires_in: 300, is_banglalink, warning: null\|"non_banglalink"}`; 429 `rate_limited` |
| POST `auth/otp/verify` | P | `{request_id, code}` | existing user: `{is_new:false, access, refresh, user: User}`; new: `{is_new:true, signup_token}`; 400 `otp_invalid` / `otp_expired` / `otp_too_many_attempts` |
| POST `auth/register` | P | `{signup_token, role: "farmer"\|"owner", name, language}` | `{access, refresh, user}`; 409 `phone_exists` |
| POST `auth/refresh` | P | `{refresh}` | `{access, refresh}` |
| POST `auth/admin-login` | P | `{phone, password}` | `{access, refresh, user}` (role admin only) |
| GET/PATCH `me` | F,O,A | PATCH `{name?, language?}` | `User` |
| GET `pumps` | F,O,A | `?q=` (name/village/upazila) | F: all active pumps; O: own pumps; A: all |
| POST `pumps` | O | Pump fields | `Pump` |
| GET/PATCH `pumps/{id}` | O (own) / F read | | `Pump` |
| GET `pumps/{id}/slots` | F,O | `?date=YYYY-MM-DD` | `{date, slots: Slot[]}` |
| GET `pumps/{id}/farmers` | O | | `UserMini[]` farmers who ever booked this pump |
| GET `pumps/{id}/day` | O | `?date=` (default today) | `{date, bookings: Booking[] (all statuses, by slot), running_booking_id}` |
| GET/POST `plots`, PATCH/DELETE `plots/{id}` | F | `{name, area_decimal, pump_id, is_default}` | `Plot` |
| GET `bookings` | F,O | `?date=&status=&pump=&upcoming=1` | `Booking[]` scoped |
| POST `bookings` | F | `{pump_id, plot_id, date, slot_no}` | `Booking` (201) |
| GET `bookings/{id}` | F (own), O (own pump) | | `Booking` + `events` |
| GET `bookings/{id}/live` | F,O | | `Live` (polled every 5 s) |
| POST `bookings/{id}/confirm` | O | | `Booking` |
| POST `bookings/{id}/remove` | O | `{reason}` | `Booking` |
| POST `bookings/{id}/cancel` | F | | `Booking` |
| POST `bookings/{id}/no-show` | O | | `Booking` |
| POST `bookings/{id}/events` | O | `{type, reason?, note?, device_time?, client_uuid?}` | `Live` (+ `duplicate` bool) |
| POST `sync` | F,O | `{actions: [{client_uuid, kind, payload, device_time}]}` | `{results: [{client_uuid, ok, error_code?, data?}]}` processed in array order |
| GET `bills` | F,O | `?status=&pump=&farmer=` | `Bill[]` |
| GET `bills/{id}` | F,O | | `Bill` |
| POST `bills/{id}/accept` | F | | `Bill` (from `pending` or `kept`) |
| POST `bills/{id}/dispute` | F | `{claimed_minutes, reason}` | `Bill` (from `pending` only) |
| POST `bills/{id}/resolve` | O | `{action: "adjust"\|"keep", note}` | `Bill` (from `disputed` only; `note` required for keep) |
| GET `payments` | F,O | `?pump=&farmer=&status=` | `Payment[]` |
| POST `payments` | O | `{pump_id, farmer_id, amount_taka, method, bkash_trx_id?, note?, client_uuid?}` | `Payment` status `confirmed` |
| POST `payments` | F | `{pump_id, amount_taka, method, bkash_trx_id?, note?}` | `Payment` status `farmer_claimed` |
| POST `payments/{id}/confirm` · `payments/{id}/reject` | O | | `Payment` |
| GET `ledger` | F,O | F: none (all pumps); O: `?pump=&farmer=` | `{rows: LedgerRow[], entries: [...]}` (entries only when one pair is selected or for a farmer) |
| GET `dues` | O | `?pump=` | `LedgerRow[]` sorted by `oldest_unpaid_date` |
| POST `dues/remind` | O | `{pump_id, farmer_id}` | `{ok:true}`; 429 if reminded in last 24 h |
| GET `notifications` · POST `notifications/read-all` | F,O | | `Notification[]` (latest 50) · `{ok:true}` |
| GET `subscription` | O | | `Subscription` |
| POST `subscription/subscribe` · `subscription/unsubscribe` · `subscription/refresh` | O | | `Subscription` |
| GET `dashboard/farmer` | F | | `{next_booking: Booking\|null, live: Live\|null, bills_to_answer: Bill[], ledger: LedgerRow[], unread: int}` |
| GET `dashboard/owner` | O | | `{pumps: Pump[], today: Booking[], running: Live\|null, requests_count, disputes_count, pending_bills_count, dues_total_taka, claimed_payments_count, subscription: Subscription, unread}` |
| GET `admin/stats` | A | | `{users:{farmer, owner, admin}, pumps, bookings_today, bills_by_status:{...}, sms:{sent, failed, received}, subscriptions:{REGISTERED, PENDING, UNREGISTERED}, applink_base_size: int\|null}` |
| GET `admin/users` · PATCH `admin/users/{id}` | A | `?role=&q=&page=` · `{is_active}` | paged `User` (+ `is_active`, `date_joined`) |
| GET `admin/pumps` · `admin/sms` · `admin/audit` | A | `?page=` (+ `?phone=` for sms) | paged lists |
| POST `applink/sms/receive?token=` | Applink | see 8.3 | `{"statusCode":"S1000","statusDetail":"Success"}` |
| POST `applink/sms/report?token=` | Applink | see 8.3 | same |
| POST `applink/subscription/notify?token=` | Applink | see 8.4 | same |
| GET `dev/sms` | P (dev only) | `?phone=` | latest 100 `SmsMessage` |
| POST `dev/sms/inbound` | P (dev only) | `{phone, message}` | `{reply}` (runs the same handler as the webhook) |
| POST `dev/subscription/notify` | P (dev only) | `{phone, status}` | `Subscription` |
| POST `dev/run-jobs` | P (dev only) | | `{job_name: count}` |

`dev/*` routes are registered only when `DEV_TOOLS_ENABLED=1`; otherwise 404.

Rate limits (`core/throttles.py`, DB-based on `OtpRequest`, no Redis): OTP request max 1 per 60 s and 5 per hour per phone, 20 per hour per IP → 429 `rate_limited` with `retry_after` seconds in `fields`. Verify: max 5 attempts per request.

`signup_token`: `django.core.signing.dumps({"phone": ..., "otp_id": ...}, salt="signup")`, valid 15 min.

Permissions (`core/permissions.py`): `IsFarmer`, `IsOwner`, `IsAdminRole`. Object scoping: farmer sees only own plots/bookings/bills/payments; owner sees only objects of own pumps; 404 (not 403) for objects outside scope.

---

## 8. Applink integration (`backend/apps/applink/`)

### 8.1 Interface (`base.py`)

```python
class ApplinkError(Exception): code: str; detail: str      # non-S1000 statusCode
class ApplinkUnavailable(Exception): ...                    # network/timeout/5xx

class ApplinkClient(Protocol):
    def otp_request(self, phone: str) -> dict          # {"reference_no", "status_code", "raw"}
    def otp_verify(self, reference_no: str, code: str) -> dict   # {"ok", "status_code", "subscription_status", "raw"}
    def sms_send(self, phones: list[str], message: str) -> dict  # {"request_id", "results":[{"phone","message_id","status_code"}], "raw"}
    def subscription_send(self, phone: str, subscribe: bool) -> dict   # {"status_code", "subscription_status", "raw"}
    def subscription_charging_info(self, phones: list[str]) -> list[dict]  # [{"phone","subscription_status","last_charged_date","last_charged_amount","status_code"}]
    def subscription_base_size(self) -> int | None
```

`client.get_client()` returns `MockApplinkClient` or `LiveApplinkClient` by `APPLINK_MODE`. Every call (both modes) writes an `ApplinkCallLog` with the password masked.

### 8.2 Known Applink facts (from dev.applink.com.bd, fetched 11–12 Dec 2026)

Base URL `https://api.applink.com.bd`. All calls `POST`, header `Content-Type: application/json;charset=utf-8`, credentials in the JSON body (`applicationId`, `password`). Success `statusCode` is `"S1000"`; codes starting `E` are errors, `P` partial.

**OTP** — `POST /otp/request`
```json
{"applicationId": "APP_000375", "password": "<api key>", "subscriberId": "tel:8801XXXXXXXXX",
 "applicationHash": "abcdefgh",
 "applicationMetaData": {"client": "MOBILEAPP", "device": "Samsung S10", "os": "android 8", "appCode": "https://play.google.com/store/apps/details?id=lk"}}
```
Response keys: `version`, `statusCode`, `referenceNo`, `statusDetail`. Request error codes: `E1301, E1312, E1313, E1603, E1856`.
`TODO(applink)`: real values for `applicationHash` and `applicationMetaData` for a web PWA (use `client: "WEBAPP"`, `device: "browser"`, `os: "web"`, `appCode: FRONTEND_URL` until confirmed); OTP length (assume 6).

`POST /otp/verify` body `{"applicationId", "password", "referenceNo", "otp"}`. Response keys: `version`, `statusCode`, `subscriptionStatus` (`INITIAL`/`REGISTERED`), `statusDetail`, `subscriberId`. Codes: `S1000` ok, `E1850` invalid OTP → `otp_invalid`, `E1851` expired → `otp_expired`, `E1855` invalid reference → `otp_invalid`, `E1603` temporary error → 503 `applink_unavailable`, `E1856` invalid request → 400. OTP valid 5 min.

**SMS send** — `POST /sms/send`
```json
{"version": "1.0", "applicationId": "APP_999999", "password": "<api key>", "message": "Hello",
 "destinationAddresses": ["tel:8801XXXXXXXXX"], "sourceAddress": "<APPLINK_SMS_SOURCE_ADDRESS>",
 "deliveryStatusRequest": "1", "encoding": "0"}
```
Encoding: `0` text, `240` flash, `245` binary (we always send `"0"`). Response keys: `version`, `requestId`, `statusCode`, `statusDetail`, `destinationResponses: [{timeStamp, address, messageId, statusCode, statusDetail}]`.
`TODO(applink)`: confirm Bangla (Unicode) text works with encoding `0` (fallback: `SMS_FORCE_ENGLISH=1`); docs show both `tel:880…` and `tel:+880…` (`APPLINK_TEL_PLUS`); omit `sourceAddress` if `APPLINK_SMS_SOURCE_ADDRESS` is empty.

**Subscription** — `POST /subscription/send` body `{"applicationId", "password", "subscriberId": "tel:…", "action": "1"}` (`"1"` subscribe, `"0"` unsubscribe, strings). Response keys: `version`, `statusCode`, `statusDetail`, `subscriptionStatus` (e.g. `UNREGISTERED`, `REGISTERED`; may be pending, store as `PENDING` when not one of these two).
`POST /subscription/getSubscriberChargingInfo` body `{"applicationId", "password", "subscriberIds": ["tel:…"]}` (max 10). Response `destinationResponses: [{subscriberId, subscriptionStatus, lastChargedDate, lastChargedAmount, numberType, statusCode, statusDetail}]`.
`POST /subscription/query-base` body `{"applicationId", "password"}` → `{"baseSize": "0", ...}` (string, parse int).

### 8.3 Inbound SMS and delivery reports (our webhooks)

- `POST /api/applink/sms/receive/?token=<APPLINK_WEBHOOK_SECRET>` — expected body (standard Applink/hSenid MO format) `{"version", "applicationId", "sourceAddress": "tel:8801…", "message", "requestId", "encoding"}`. Save `SmsMessage(direction=in, status=received)`, run `smsbot.handlers.handle_inbound(phone, message)`, send the reply via `sms_send`, return `{"statusCode":"S1000","statusDetail":"Success"}`.
  `TODO(applink)`: the docs page also describes `/sms/receive` as something the app calls (polling). We implement the push webhook; if Applink confirms polling, add a `run_jobs` job that polls and feeds the same handler.
- `POST /api/applink/sms/report/?token=…` — body `{"destinationAddress", "timeStamp" (yyMMddHHmm), "requestId", "deliveryStatus"}`. Match `SmsMessage` by `applink_message_id == requestId` (`TODO(applink)`: docs say match by `messageId`; try both `requestId` and `messageId` keys) and update `delivery_status`.
- Webhook security: reject (403) if `token` ≠ `APPLINK_WEBHOOK_SECRET`; if `APPLINK_ALLOWED_IPS` is set, reject other source IPs (use `X-Forwarded-For` first hop only behind our own Nginx); if the body has `applicationId`, it must equal `APPLINK_APP_ID` (live mode only). Log every inbound call in `ApplinkCallLog(direction=inbound)`. Webhooks are CSRF-exempt and unauthenticated (JWT not required).

### 8.4 Subscription notify (our webhook)

`POST /api/applink/subscription/notify/?token=…` — body `{"timeStamp", "version", "applicationId", "password", "subscriberId", "frequency", "status"}`. Find the owner by phone (ignore non-owners but log), set `Subscription.status` (`REGISTERED`/`UNREGISTERED`, anything else → `PENDING`), `frequency`, `last_notified_at`, `last_payload` (password masked), audit `subscription.notify`, notify owner `plan_status`.

### 8.5 Mock mode (`mock.py`) — what the demo video shows

- `otp_request`: reference `MOCK-<uuid>`, writes an outgoing `SmsMessage` "PaniPala OTP: 123456" to the inbox. Returns S1000.
- `otp_verify`: code `"123456"` → S1000 with `subscription_status: "INITIAL"`; anything else → E1850. (Expiry is enforced by our own `OtpRequest.expires_at` in both modes.)
- `sms_send`: saves `SmsMessage(direction=out, status=sent, mode=mock, applink_message_id=MOCK-…, delivery_status=DELIVERED)`.
- `subscription_send(subscribe=True)`: returns `PENDING`; if `MOCK_SUBSCRIPTION_AUTO_CONFIRM=1`, immediately calls the same notify handler with `REGISTERED` (so the demo shows the callback in `ApplinkCallLog`). `subscribe=False` → handler with `UNREGISTERED`.
- `subscription_charging_info`: returns current DB status, `last_charged_amount: "50"`, today's date.
- `subscription_base_size`: count of REGISTERED subscriptions.

**Risk to keep visible (docs/applink.md + README):** Applink's OTP page says a successful OTP verify activates the app's subscription. If true, farmers logging in could be charged. Mitigation built in: `APPLINK_OTP_APP_ID/PASSWORD` can point to a separate free Applink app used only for login, while the Owner Plan uses `APPLINK_APP_ID`. We store `OtpRequest.applink_subscription_status` to detect it. Confirm with Applink before go-live.

### 8.6 Live mode (`live.py`)

`requests.post(APPLINK_BASE_URL + path, json=body, timeout=APPLINK_TIMEOUT_SECONDS)`. HTTP error / timeout → `ApplinkUnavailable` (API returns 503 `applink_unavailable`). Non-`S1000` → `ApplinkError(code, detail)`. No automatic retry except SMS via the jobs runner. Every unknown field handling has a `# TODO(applink)` comment.

---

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

---

## 10. Frontend rules

### 10.1 Routes (React Router)

| Path | Role | Page |
|---|---|---|
| `/login` → `/otp` → `/register` | public | phone, OTP (6 boxes, resend after 60 s), role + name + language (only for new users) |
| `/admin-login` | public | phone + password (admin) |
| `/f`, `/f/book`, `/f/bookings`, `/f/bookings/:id`, `/f/bills`, `/f/bills/:id`, `/f/ledger`, `/f/plots` | farmer | Home, Book, Bookings, BookingDetail (live), Bills, BillDetail, Ledger, Plots |
| `/o`, `/o/pumps/new`, `/o/pumps/:id`, `/o/inbox`, `/o/today`, `/o/turn/:id`, `/o/bills`, `/o/bills/:id`, `/o/dues`, `/o/payments`, `/o/subscription` | owner | Home, PumpForm, Inbox, Today, TurnControl, Bills, BillDetail, Dues, Payments, Subscription |
| `/admin`, `/admin/users`, `/admin/pumps`, `/admin/sms`, `/admin/audit` | admin | Admin panel |
| `/notifications`, `/settings` | any logged in | |
| `/dev/sms` | public, only when `VITE_DEV_TOOLS=1` | SMS inbox + simulators |

After login redirect by role: farmer → `/f`, owner → `/o` (or `/o/pumps/new` if no pump), admin → `/admin`. `RequireRole` sends a wrong role to its own home.

### 10.2 Layout and responsiveness

- `AppShell`: below `md` (768 px) a fixed **bottom nav** (max 5 items, icon + label) and a top bar with title, language toggle, notification bell; from `md` up a **left sidebar** with the same items + more, content max width `max-w-5xl`.
- Farmer bottom nav: Home, Book, Bills, Ledger, More(→ Plots, Bookings, Notifications, Settings). Owner: Home, Today, Inbox, Dues, More(→ Bills, Payments, Pump, Subscription, Notifications, Settings). Admin: sidebar only (bottom nav: Dashboard, Users, Pumps, SMS, Audit).
- Touch targets ≥ 44 px, base font 16 px (Bangla 17 px), high contrast, green/teal brand (`emerald`), status colours: pending amber, accepted/agreed green, disputed red, paused orange, running blue.
- No layout may overflow horizontally at 360 px width. Tables become stacked cards below `md`.

### 10.3 i18n

- `react-i18next`, resources `bn.json` (default) and `en.json` with **identical key sets** (a vitest test checks this). Language from `user.language`, else `localStorage`, else `bn`. Toggle in top bar; when logged in, also `PATCH /me`.
- `i18n/format.ts`: `num(n)` uses `Intl.NumberFormat(lang === "bn" ? "bn-BD" : "en-BD")` (Bangla numerals in bn), `taka(n)` → `৳১৫০` / `৳150`, `date(d)`, `time(t)` (24 h), `duration(seconds)` → `১ ঘ ৩০ মি` / `1 h 30 m`.
- Never hard-code user-visible strings in components; every status/reason/kind has a key (`status.booking.running`, `reason.power_cut`, `notif.bill_issued`, `error.slot_taken`, …). API error codes map to `error.<code>` with a generic fallback.

### 10.4 Data fetching

- `api/client.ts`: `apiFetch(path, {method, body})` adds JWT, on 401 tries one refresh then logs out; throws `ApiError{status, code, message, fields}`.
- `api/types.ts` mirrors section 7.1 exactly.
- TanStack Query; `refetchInterval = VITE_POLL_MS` only for `bookings/{id}/live`, `pumps/{id}/day`, `dashboard/*`, with `refetchIntervalInBackground: false`.
- `TurnTimer` ticks every second locally: `run_seconds + (Date.now() - fetchedAt)` while running, using `server_time` to compute a clock offset, so the timer keeps running between polls and offline.

### 10.5 PWA and offline (Phase 11 details)

- `vite-plugin-pwa` with `registerType: "autoUpdate"`, manifest (name "PaniPala", short_name "PaniPala", `lang: "bn"`, theme `#047857`, icons 192/512/maskable, `display: "standalone"`, `start_url: "/"`). Precache the app shell (JS, CSS, fonts, icons). Do **not** add a Workbox runtime cache for `/api/*`: offline data comes only from the query persister below, so there is one source of truth.
- `offline/persister.ts`: persist the TanStack Query cache to IndexedDB (Dexie table `queryCache`) for keys `dashboard`, `bookings`, `bills`, `ledger`, `pumps/day`, `plots`; max age 7 days.
- `offline/outbox.ts`: Dexie table `outbox {client_uuid, kind, payload, device_time, created_at, status: "queued"|"sent"|"failed", error_code}`. Kinds: `turn_event`, `bill_accept`, `bill_dispute`, `payment_record`. When offline (or a request fails with a network error) these actions are queued and the UI updates optimistically (the turn timer is computed locally from queued events with `lib/billing.ts`).
- `offline/sync.ts`: on `online` event, on app start, and every 30 s while online, POST `sync` with all queued actions in creation order; mark each result; failed ones show in a "Not synced" list with the error and a Discard button.
- `OfflineBanner`: shows "Offline — actions will sync later" + queued count.

---

## 11. "Stop and report" format (end of every phase)

Reply with exactly these headings, then STOP and wait:

1. **Phase N done:** one-sentence summary.
2. **Files created/changed:** list.
3. **Commands I ran and results:** `pytest -q` → "X passed", `npm run build` → ok/fail, `npm test -- --run` → "Y passed", migrations created.
4. **How Alice can verify (step by step):** commands to run, URLs to open (`http://localhost:5173/...`, `http://localhost:8000/admin/`), what she should see. Include demo phone numbers and OTP `123456` where relevant.
5. **Acceptance checklist:** copy the phase's checklist with ✅/❌ per line.
6. **Assumptions and deviations:** anything not specified here that you decided.
7. **Known gaps / TODOs:** including any `TODO(applink)`.
8. **Commit:** hash and message.

---

## 12. Cut list (if behind schedule)

Drop in this order, and say so in `PROGRESS.md` and the README:
1. Phase 15 (live swap) — keep mock; explain in video that Applink credentials are pending.
2. Phase 11 outbox queue — keep only the installable PWA + persisted read cache.
3. Owner SMS commands (`START/PAUSE/RESUME/STOP/LIST`) — keep farmer commands.
4. Admin React panel beyond `admin/stats` + `admin/sms` (Django admin covers the rest).
5. `turn_shifted` notification and R5 priority badge.
Never cut: OTP login, booking, Start/Pause/Resume/Stop with correct billing, Accept/Dispute, ledger/dues, SMS inbox demo, Subscription flow, Bangla UI, responsive layout.

---

## 13. `CLAUDE.md` (create in Phase 0 with exactly this content)

```markdown
# PaniPala — rules for Claude Code

Spec: docs/MASTER_PROMPT.md (binding). Product: docs/PaniPala-proposal.md. Progress: docs/PROGRESS.md.

## Workflow
- Do only the phase Alice asks for. Stop and report (MASTER_PROMPT section 11). Never start the next phase.
- Touch only files allowed by the phase; ask before touching others.
- Do not invent names. Models, fields, statuses, endpoints and env vars come from MASTER_PROMPT sections 3–9.
- Applink: only fields from MASTER_PROMPT section 8 / docs/applink.md. Unknowns stay `# TODO(applink): ...`.
- Pin versions from what pip/npm actually installed. Never write versions from memory.
- End of phase: tests + build pass, update docs/PROGRESS.md, `git commit -m "phase N: ..."`.

## Backend
- Run: `cd backend && source .venv/bin/activate && python manage.py runserver`; tests: `pytest -q`; jobs: `python manage.py run_jobs`.
- Writes only via services.py inside transaction.atomic(); views stay thin. Booking status changes only via bookings/state.py.
- billing/engine.py is pure (no Django, no now()). Same test vectors as frontend: shared/billing_cases.json.
- Money = integer taka. Time = Asia/Dhaka, aware datetimes. Phone = core.phone.normalize_phone → 8801XXXXXXXXX.
- Every state change writes core.AuditLog. Errors: core.exceptions.DomainError(code, message, status).
- Objects outside a user's scope return 404.
- No secrets in git. Only .env.example files are committed.

## Frontend
- Run: `cd frontend && npm run dev`; build: `npm run build`; tests: `npm test -- --run`.
- React + Vite + TS + Tailwind v4 (@tailwindcss/vite, no tailwind.config.js). TanStack Query, react-i18next, vite-plugin-pwa, dexie.
- No hard-coded user-visible strings: add keys to both src/i18n/bn.json and en.json.
- api/types.ts mirrors the API contract. Polling 5 s only on live/day/dashboard queries.
- Mobile first: bottom nav < md, sidebar ≥ md, no horizontal overflow at 360 px, touch targets ≥ 44 px.
```

---

## 14. Phases

Each phase lists: **Goal · Files allowed · Tasks · Out of scope · Acceptance checklist · Stop and report.** "Files allowed" also always includes `docs/PROGRESS.md`, `docs/api.md` (keep in sync if endpoints change) and lock files.

---

### Phase 0 — Repo setup, CLAUDE.md, skeletons

**Goal:** a monorepo where an empty Django API and an empty React PWA shell both run.

**Files allowed:** `CLAUDE.md`, `README.md`, `.gitignore`, `docs/*`, `shared/billing_cases.json`, `backend/manage.py`, `backend/config/*`, `backend/apps/core/*` (only `__init__.py`, `apps.py`, `views.py` with health), `backend/requirements.txt`, `backend/pytest.ini`, `backend/.env.example`, `backend/conftest.py`, `frontend/*` (scaffold only).

**Tasks:**
1. `git init`; `.gitignore` for Python, Node, `.env`, `db.sqlite3`, `dist`, `.venv`, `node_modules`, `*.log`.
2. Create `CLAUDE.md` (section 13 verbatim), `docs/PROGRESS.md` (heading + Phase 0 entry), `docs/api.md` (copy of section 7), `docs/applink.md` (copy of section 8), `docs/sms-commands.md` (copy of section 9).
3. Write `shared/billing_cases.json` with the six cases from 6.1 (times as ISO strings with `+06:00`, date 2027-02-06).
4. Backend: `python3.12 -m venv backend/.venv`, install the backend packages from section 3, `django-admin startproject config backend`, settings read env via `python-dotenv` + `dj_database_url` (keys of 3.3), `TIME_ZONE="Asia/Dhaka"`, `USE_TZ=True`, `LANGUAGE_CODE="en"`, DRF default auth = simplejwt, CORS from env, whitenoise, `apps.core` installed, `GET /api/health/`. **Do not run `migrate` yet** (custom user comes in Phase 1).
5. `pytest.ini` (`DJANGO_SETTINGS_MODULE=config.settings`), one test for `/api/health/`.
6. Frontend: `npm create vite@latest frontend -- --template react-ts`; install `tailwindcss @tailwindcss/vite react-router-dom @tanstack/react-query i18next react-i18next dexie vite-plugin-pwa @fontsource/noto-sans-bengali` and dev `vitest`; Tailwind v4 setup; `npm test` script = `vitest`.
7. Minimal `AppShell` with placeholder bottom nav (mobile) / sidebar (desktop), `LanguageToggle`, i18n with `bn.json`/`en.json` (keys: `app.name`, `nav.*`, `common.*`), Bangla font loaded, a Home page that calls `/api/health/` and shows `applink_mode`.
8. `frontend/.env.example`, README with run instructions for both apps.

**Out of scope:** models, auth, PWA manifest/service worker (Phase 11), any feature page.

**Acceptance checklist:**
- [ ] `cd backend && pytest -q` passes (≥ 1 test); `python manage.py runserver` → `/api/health/` returns `{"status":"ok","applink_mode":"mock",...}`.
- [ ] `cd frontend && npm run build` passes; `npm run dev` shows the shell in Bangla with a working বাংলা/English toggle; bottom nav at 375 px, sidebar at 1280 px.
- [ ] `CLAUDE.md`, `docs/*`, `shared/billing_cases.json` exist; no `.env` committed.
- [ ] Commit `phase 0: repo setup`.

**Stop and report.**

---

### Phase 1 — Data models, billing engine, state machine, Django admin

**Goal:** every model from section 4, the pure billing engine, the state machine skeleton and admin, all tested.

**Files allowed:** `backend/apps/{core,accounts,pumps,bookings,billing,notifications,applink,subscriptions}/` → `__init__.py, apps.py, models.py, admin.py, migrations/, tests/`; `core/{phone.py,money.py,timeutil.py,codes.py,exceptions.py,audit.py}`; `billing/engine.py`; `bookings/state.py`; `config/settings.py` (INSTALLED_APPS, AUTH_USER_MODEL, exception handler).

**Tasks:**
1. Create the apps and **all** models of section 4 with exact fields, choices, constraints, `__str__`. Set `AUTH_USER_MODEL` before the first `makemigrations`.
2. `core/phone.py` (4.11), `core/codes.py` (4.10), `core/money.py` (`amount_for`), `core/timeutil.py` (`now()`, `today()`, `local_dt(date, time)`), `core/exceptions.py` (DomainError + DRF handler), `core/audit.py` (`audit(actor, action, obj, before, after, source, ip=None)`).
3. `billing/engine.py` (6.1) — pure; tests load `shared/billing_cases.json` and check all cases, plus invalid sequences and `live_state` (makeup cap 3600, overrun, pause limit).
4. `bookings/state.py`: `transition(...)` implementing the full table of section 5 **except** notifications (just leave a hook call `on_transition(booking, action)` that does nothing yet) and except bill creation, which calls `billing.services.create_bill_for(booking)` (implement it now using the engine).
5. Django admin for every model (read-only for `TurnEvent`, `AuditLog`, `ApplinkCallLog`; list filters on status).
6. Tests: phone normalization (valid/invalid/Bangla digits/Banglalink detection), codes alphabet/uniqueness, every allowed and forbidden transition, unique active slot constraint, bill created on stop with correct numbers.

**Out of scope:** API endpoints, serializers, Applink, notifications, frontend.

**Acceptance checklist:**
- [ ] `python manage.py migrate` works on a fresh SQLite DB; `createsuperuser` asks for phone + password.
- [ ] All 6 billing cases pass; karim_power_cut gives 90 min / ৳150.
- [ ] Each transition row of section 5 has a passing test, plus at least 6 forbidden-transition tests.
- [ ] Django admin shows all models.
- [ ] Commit `phase 1: models, engine, state machine`.

**Stop and report.**

---

### Phase 2 — Applink module (mock + live adapters, webhooks, dev SMS inbox)

**Goal:** a working Applink layer in mock mode, live adapter written from section 8, and a dev page that shows every SMS.

**Files allowed:** `backend/apps/applink/*`, `backend/apps/core/{views.py,jobs.py}` (dev routes, empty jobs runner), `backend/apps/notifications/services.py` (`send_sms` only), `backend/apps/subscriptions/services.py` (`apply_notify` stub), `backend/config/urls.py`, `backend/config/settings.py` (APPLINK_* settings), `frontend/src/pages/dev/SmsInbox.tsx`, `frontend/src/routes.tsx`, `frontend/src/api/*`, i18n files.

**Tasks:**
1. `base.py`, `mock.py`, `live.py`, `client.py` exactly as section 8; `ApplinkCallLog` for every call (password masked).
2. Webhooks `sms/receive`, `sms/report`, `subscription/notify` with the security checks of 8.3. For now `sms/receive` stores the message and replies with a fixed "PaniPala: command received" (real handler in Phase 9); `subscription/notify` calls a stub `subscriptions.services.apply_notify(phone, status, payload)` that updates `Subscription` (full logic in Phase 10).
3. Dev endpoints `dev/sms`, `dev/sms/inbound`, `dev/subscription/notify`, `dev/run-jobs` (calls an empty `core/jobs.py` runner for now) registered only when `DEV_TOOLS_ENABLED=1`.
4. `notifications/services.py#send_sms(user_or_phone, body, kind)` → `get_client().sms_send`, saves `SmsMessage`, catches `ApplinkError/ApplinkUnavailable` → `status=failed`.
5. Live adapter tests use `unittest.mock.patch("requests.post")` with the documented response shapes (no network).
6. Frontend `/dev/sms`: list of SMS (newest first, direction badge, phone, body, time, delivery status), auto-refresh 5 s, filter by phone, a "Simulate incoming SMS" form (phone + message → shows reply), a "Simulate subscription notify" form, a "Run jobs now" button.

**Out of scope:** OTP endpoints (Phase 3), SMS command parsing (Phase 9), subscription UI (Phase 10).

**Acceptance checklist:**
- [ ] With `APPLINK_MODE=mock`, `send_sms` creates an out message visible on `/dev/sms`.
- [ ] Webhook without the correct `token` → 403; with token → `{"statusCode":"S1000",...}` and an inbound `ApplinkCallLog`.
- [ ] Live adapter unit tests build the exact JSON bodies of section 8.2 (assert keys) and map `S1000`/`E1850`/timeouts correctly.
- [ ] `DEV_TOOLS_ENABLED=0` → `/api/dev/*` returns 404.
- [ ] No password appears in any `ApplinkCallLog`.
- [ ] Commit `phase 2: applink adapters`.

**Stop and report.**

---

### Phase 3 — OTP auth, registration, roles

**Goal:** a user can log in with phone + OTP, register once as farmer or owner, and land on their role home. Admin can log in with password.

**Files allowed:** `backend/apps/accounts/*`, `backend/apps/core/{permissions.py,throttles.py,middleware.py}`, `backend/config/{settings.py,urls.py}`, `frontend/src/{auth/*,api/*,pages/auth/*,routes.tsx,App.tsx,components/layout/*,i18n/*}`, placeholder `pages/farmer/Home.tsx`, `pages/owner/Home.tsx`, `pages/admin/Dashboard.tsx`, `pages/Settings.tsx`.

**Tasks:**
1. Endpoints `auth/otp/request`, `auth/otp/verify`, `auth/register`, `auth/refresh`, `auth/admin-login`, `me` exactly as 7.2 (rate limits, attempts, 5-min expiry, signup token, one phone = one role → 409 `phone_exists`).
2. On verify success: set `otp_verified_at`, store `applink_subscription_status`. On register: create `Subscription(UNREGISTERED)` for owners.
3. simplejwt settings from env; refresh rotation; `last_seen_at` middleware (≤ once per 5 min).
4. Permissions `IsFarmer`, `IsOwner`, `IsAdminRole`.
5. Frontend: Login (phone input accepting `01XXXXXXXXX`, Banglalink warning), Otp (6-digit, resend timer 60 s, shows "Demo OTP: 123456" hint when `VITE_DEV_TOOLS=1`), Register (role cards Farmer/Pump owner with icons, name, language), AdminLogin, AuthContext (tokens in localStorage, `user`), RequireRole, role-based redirect, logout in Settings, language saved to `/me`.
6. Tests: full OTP flow in mock, wrong code, expired (time-machine), too many attempts, rate limit, register twice → 409, existing user login, role permission checks, admin-login rejects non-admin.

**Out of scope:** profile pages beyond Settings, pumps, plots.

**Acceptance checklist:**
- [ ] New number → OTP `123456` → Register as owner → lands on `/o`; logging in again goes straight to `/o`.
- [ ] Same flow as farmer → `/f`. A farmer cannot open `/o` (redirected) and gets 403 from owner APIs.
- [ ] Non-Banglalink number shows the warning but works in mock.
- [ ] 6th verify attempt → `otp_too_many_attempts`; second request within 60 s → 429.
- [ ] OTP SMS visible on `/dev/sms`.
- [ ] Commit `phase 3: otp auth`.

**Stop and report.**

---

### Phase 4 — Pumps, plots, profiles

**Goal:** owners register and edit pumps; farmers add plots and pick a nearest pump; anyone can browse pumps and slots.

**Files allowed:** `backend/apps/pumps/*`, `backend/config/urls.py`, `frontend/src/pages/owner/PumpForm.tsx`, `frontend/src/pages/farmer/Plots.tsx`, `frontend/src/components/SlotGrid.tsx`, `frontend/src/{api/*,routes.tsx,i18n/*,components/ui/*}`, `pages/Settings.tsx`.

**Tasks:**
1. Endpoints `pumps` (list/create/get/patch), `pumps/{id}/slots`, `plots` CRUD, with validation of 4.3/4.4 and `slots_for` (6.2). `plan_active` field from 6.6 (Subscription exists from Phase 3).
2. Rate change only changes `Pump.hourly_rate` (R3 lock happens at confirm).
3. Default plot rule: first plot is default; setting another default unsets the old one; deleting a plot with active bookings → 409 `plot_in_use`.
4. Frontend: PumpForm (all fields, slot length select 60/90/120/180, time pickers, season dates, shows computed slot count and a preview list of slot times); Plots (list + add/edit, area input with unit switch bigha/decimal, pump search select); Settings (name, language).
5. Owner with no pump is redirected to `/o/pumps/new` after login.
6. Tests: validation errors, owner can't edit another owner's pump (404), slot computation (06:00–18:00 / 120 → 6 slots), slot states `free/taken/mine/past/closed`.

**Out of scope:** booking creation (Phase 5), subscription UI.

**Acceptance checklist:**
- [ ] Owner creates "Rahim Mia pump" 06:00–18:00, 120 min, ৳100/h → 6 slots shown in preview.
- [ ] Farmer adds 2 plots (2 bigha → 66 decimal) linked to that pump; first is default.
- [ ] `GET /api/pumps/{id}/slots?date=` returns 6 slots with correct states.
- [ ] Works at 360 px and 1280 px.
- [ ] Commit `phase 4: pumps and plots`.

**Stop and report.**

---

### Phase 5 — Booking calendar and owner inbox

**Goal:** farmers book free slots; owners confirm or remove; farmers cancel; everyone sees their bookings.

**Files allowed:** `backend/apps/bookings/{services.py,serializers.py,views.py,urls.py,tests/}`, `backend/apps/notifications/*` (models already exist; implement `notify` + templates for booking kinds), `frontend/src/pages/farmer/{Book.tsx,Bookings.tsx,BookingDetail.tsx}`, `frontend/src/pages/owner/Inbox.tsx`, `frontend/src/pages/Notifications.tsx`, `frontend/src/components/*`, `frontend/src/{api/*,routes.tsx,i18n/*}`.

**Tasks:**
1. Endpoints `bookings` (list/create), `bookings/{id}`, `confirm`, `remove`, `cancel`, `notifications`, `notifications/read-all`. All via `state.transition`.
2. Implement `notify()` (6.7) and wire `on_transition` for `booking_requested`, `booking_confirmed`, `booking_removed`, `booking_cancelled`. SMS templates for these kinds in `templates.py` (bn + en).
3. R5 priority on create (6.4) — the flag logic only.
4. Frontend Book: step 1 pump (default from default plot) → step 2 date strip (today..+14, Bangla weekday names) → step 3 `SlotGrid` (free/taken/mine/past) → step 4 plot → confirm. Bookings list (upcoming / past tabs, status badges). Owner Inbox: requests first (priority first), each with farmer name, phone, plot, area, slot; Confirm button; Remove opens a reason modal (presets: "pump repair", "slot double-booked", "other" + text).
5. Notification bell with unread count (poll 30 s) and Notifications page rendering `notif.<kind>`.
6. Tests: booking window, season, slot taken (race: unique constraint → 409 `slot_taken`), cancel 2 h rule, remove reason required, owner of another pump gets 404, plan inactive → 403 `plan_inactive` (set `SUBSCRIPTION_REQUIRED=1` and status UNREGISTERED), notifications created, `booking_confirmed` SMS only when `last_seen_at` is old.

**Out of scope:** turn control, bills.

**Acceptance checklist:**
- [ ] Farmer books slot 3 tomorrow → owner sees it in Inbox → Confirm → farmer sees `confirmed` with locked rate ৳100.
- [ ] Second farmer cannot book the same slot (UI shows taken; API 409).
- [ ] Remove with reason → farmer gets in-app + SMS (`/dev/sms`).
- [ ] Cancel blocked inside 2 h.
- [ ] Commit `phase 5: booking`.

**Stop and report.**

---

### Phase 6 — Turn control, live status, bills, jobs

**Goal:** owner runs a turn with Start/Pause/Resume/Stop; farmer watches it live; a correct bill is created; jobs enforce R5–R7.

**Files allowed:** `backend/apps/bookings/{live.py,services.py,views.py,urls.py,serializers.py,tests/}`, `backend/apps/billing/{services.py,serializers.py,views.py,urls.py,tests/}`, `backend/apps/core/{jobs.py,management/commands/run_jobs.py}`, `backend/apps/notifications/templates.py`, `backend/apps/pumps/views.py` (`pumps/{id}/day`), `frontend/src/lib/billing.ts`, `frontend/src/test/billing.test.ts`, `frontend/src/components/{TurnTimer.tsx,EventLog.tsx,BillCard.tsx}`, `frontend/src/pages/owner/{Today.tsx,TurnControl.tsx}`, `frontend/src/pages/farmer/BookingDetail.tsx`, `frontend/src/{api/*,i18n/*,routes.tsx}`.

**Tasks:**
1. `bookings/{id}/events` (6.3: idempotency by `client_uuid`, effective time, clamp, order check, clock flag), `bookings/{id}/live`, `bookings/{id}/no-show`, `pumps/{id}/day`, `bills` list/detail (read only this phase).
2. On stop: bill + `bill_issued` SMS + next farmer `turn_next`; on pause/resume/stop: `turn_shifted` (6.3).
3. Jobs 1–6 of 6.8 in `core/jobs.py`; `run_jobs` and `run_jobs --loop 60`; `dev/run-jobs` calls them.
4. `lib/billing.ts` port + vitest over `shared/billing_cases.json` (import the JSON via relative path).
5. Owner Today: list of today's slots with farmer, status, buttons by state (Start / No-show / open TurnControl). TurnControl: big timer, **Start**, **Pause** (reason sheet: বিদ্যুৎ নেই / পাম্প নষ্ট / কৃষকের অনুরোধ / অন্যান্য), **Resume**, **Stop** (confirm dialog showing minutes and amount), event log, overrun warning, expected end.
6. Farmer BookingDetail live view: queue position ("আপনার আগে ২ জন"), "You are next" state, running timer, pause banner with reason, expected end, estimated amount, event log; polls 5 s.
7. Tests: Karim scenario end-to-end through the API with time-machine (bill 90 / ৳150), duplicate `client_uuid`, out-of-order 409, device time in the future clamped, clock flag > 12 h, start blocked when another turn running, R5 auto stop after 60 min pause + priority on next booking, R6 overrun alert once, R7 reminder at 24 h and auto-accept at 72 h, no-show timing, jobs idempotent (running twice changes nothing).

**Out of scope:** accept/dispute UI, payments, ledger, offline queue.

**Acceptance checklist:**
- [ ] Owner Start → Pause (power cut) → Resume → Stop; farmer screen updates within 5 s; bill shows run/paused minutes and the correct amount.
- [ ] `bill_issued` SMS in `/dev/sms` with the bill code.
- [ ] `python manage.py run_jobs` prints counts; R5/R6/R7 tests pass.
- [ ] Backend and frontend billing tests both pass on the same JSON.
- [ ] Commit `phase 6: turn control and billing`.

**Stop and report.**

---

### Phase 7 — Bill accept/dispute, payments, ledger, dues

**Goal:** the money loop: farmer accepts/disputes, owner resolves, owner records payments, both see the same ledger and the owner sees dues.

**Files allowed:** `backend/apps/billing/*`, `backend/apps/notifications/templates.py`, `frontend/src/pages/farmer/{Bills.tsx,BillDetail.tsx,Ledger.tsx}`, `frontend/src/pages/owner/{Bills.tsx,BillDetail.tsx,Dues.tsx,Payments.tsx}`, `frontend/src/components/*`, `frontend/src/{api/*,i18n/*,routes.tsx}`.

**Tasks:**
1. Endpoints `bills/{id}/accept`, `dispute`, `resolve`, `payments` (both roles), `payments/{id}/confirm|reject`, `ledger`, `dues`, `dues/remind` (7.2, R7, R8, R11, 6.5).
2. Notifications `bill_disputed`, `bill_resolved`, `payment_recorded`, `payment_claimed`, `dues_reminder`, `bill_auto_accepted`.
3. Farmer BillDetail: the bill table from proposal Page 8 (pump, date/slot, run intervals, pauses with reasons, billed minutes × rate = amount, status, rules link), **Accept** and **Dispute** (claimed minutes + reason), auto-accept countdown, clock-flag warning. Bills list with filters (needs answer / agreed / disputed).
4. Owner BillDetail: dispute panel showing farmer's claimed minutes vs billed, event log, **Adjust** / **Keep** (note). Dues board (oldest first, balance, pending, disputed, Remind button, Record payment button). Payments page: record payment (farmer select from `pumps/{id}/farmers`, amount, cash/bKash, TrxID), farmer claims to confirm/reject.
5. Farmer Ledger: per-pump summary cards + entries list; "I paid" form (creates `farmer_claimed`).
6. Tests: accept from pending/kept only, dispute validation (claimed < billed), adjust recomputes amount with locked rate, keep requires note, ledger math incl. FIFO `is_paid`, negative balance (advance), claims not counted until confirmed, remind 24 h limit, scoping 404s.

**Out of scope:** dashboards, SMS commands.

**Acceptance checklist:**
- [ ] Karim accepts ৳150 → owner records ৳150 bKash → both ledgers show balance ৳0, bill `is_paid`.
- [ ] Dispute 80 min → owner Adjust → bill 80 min / ৳133, status `adjusted`, farmer SMS.
- [ ] Dues board sorted by oldest unpaid; Remind sends SMS once per 24 h.
- [ ] Commit `phase 7: ledger and payments`.

**Stop and report.**

---

### Phase 8 — Dashboards (farmer, owner, admin)

**Goal:** a useful home screen for each role and the simple admin panel.

**Files allowed:** `backend/apps/dashboard/*`, `backend/config/urls.py`, `frontend/src/pages/farmer/Home.tsx`, `frontend/src/pages/owner/Home.tsx`, `frontend/src/pages/admin/*`, `frontend/src/components/*`, `frontend/src/{api/*,i18n/*,routes.tsx}`.

**Tasks:**
1. `dashboard/farmer`, `dashboard/owner`, `admin/stats`, `admin/users` (+ PATCH is_active), `admin/pumps`, `admin/sms`, `admin/audit` (7.2). Admin lists paginated (page size 50).
2. Farmer Home: next-turn card (live if today), "bills to answer" list with Accept shortcut, balance per pump, quick actions (Book, Ledger).
3. Owner Home: plan status banner (if not REGISTERED: "Subscribe to take bookings"), running turn card (live), today's timeline, counters (requests, disputes, pending bills, dues total, claimed payments) linking to pages.
4. Admin: stat cards, users table (search, role filter, activate/deactivate), pumps table, SMS log (filter by phone), audit log. Desktop-first but usable on mobile (cards).
5. Tests: dashboard payload keys, admin endpoints 403 for non-admin, deactivated user cannot refresh token.

**Out of scope:** charts beyond simple counters.

**Acceptance checklist:**
- [ ] Each role's home loads in < 1 s locally and shows the right data after the Phase 6–7 scenario.
- [ ] Admin can deactivate a user; that user is logged out on next refresh.
- [ ] Commit `phase 8: dashboards`.

**Stop and report.**

---

### Phase 9 — SMS fallback commands

**Goal:** every command of section 9 works through the inbound webhook and the dev simulator.

**Files allowed:** `backend/apps/smsbot/*`, `backend/apps/applink/webhooks.py`, `backend/apps/notifications/templates.py`, `docs/sms-commands.md`.

**Tasks:**
1. `parser.py`: `parse(text) -> Command(name, args) | ParseError` (normalization of section 9).
2. `handlers.py`: `handle_inbound(phone, text) -> str` (reply text), calling the same services with `source="sms"`; error code → reply mapping; replies ≤ 2 segments in user language.
3. Wire into the `sms/receive` webhook and `dev/sms/inbound`.
4. Tests: one test per command (happy path) + unknown command, missing keyword, unregistered sender, farmer using owner command, `NO` with bad minutes, `PAUSE` with two running turns, Bangla digits (`PANI SLOT ৬`).

**Out of scope:** UI changes (the dev inbox already exists).

**Acceptance checklist:**
- [ ] On `/dev/sms`: Salma sends `PANI SLOT <day>` → list; `PANI BOOK <day> 4` → booking appears in owner Inbox; after a turn `PANI OK <code>` → bill accepted; `PANI DUE` → balance.
- [ ] Owner `PANI START <code>` / `PANI PAUSE` / `PANI RESUME` / `PANI STOP` produce the same bill as the app.
- [ ] Commit `phase 9: sms commands`.

**Stop and report.**

---

### Phase 10 — Owner subscription (Owner Plan ৳50/month)

**Goal:** owners subscribe/unsubscribe through Applink Subscription; the plan gates bookings and turns.

**Files allowed:** `backend/apps/subscriptions/*`, `backend/apps/applink/{mock.py,webhooks.py}`, `backend/config/urls.py`, `frontend/src/pages/owner/Subscription.tsx`, `frontend/src/pages/owner/Home.tsx` (banner only), `frontend/src/{api/*,i18n/*,routes.tsx}`.

**Tasks:**
1. `subscription` GET, `subscribe`, `unsubscribe`, `refresh` (charging info) and full `apply_notify` (8.4). Audit every change; notify `plan_status`.
2. Enforce 6.6 everywhere (create/confirm/start blocked → 403 `plan_inactive`; pause/resume/stop allowed; farmers keep read access). Pumps list shows `plan_active`.
3. Owner Subscription page: price ৳50/month "charged to your Banglalink balance", status badge, Subscribe / Unsubscribe (confirm dialog), last charge, "Refresh status". Show "Waiting for Applink confirmation" while `PENDING`.
4. `admin/stats.applink_base_size` from `subscription_base_size()`.
5. Tests: mock auto-confirm path, notify UNREGISTERED makes pump read-only, running turn can still stop, notify for unknown phone is logged and ignored, webhook token check.

**Out of scope:** real charging, invoices.

**Acceptance checklist:**
- [ ] New owner → Subscribe → `REGISTERED` (callback visible in Django admin `ApplinkCallLog`) → farmers can book.
- [ ] `/dev/sms` "Simulate subscription notify" UNREGISTERED → farmers see pump paused; existing bills/ledger still visible.
- [ ] Commit `phase 10: subscription`.

**Stop and report.**

---

### Phase 11 — PWA and offline

**Goal:** installable PWA; ledger, bookings and today's schedule readable offline; turn events, accept/dispute and payments queued offline and synced in order.

**Files allowed:** `frontend/vite.config.ts`, `frontend/public/icons/*`, `frontend/index.html`, `frontend/src/offline/*`, `frontend/src/components/OfflineBanner.tsx`, `frontend/src/pages/owner/TurnControl.tsx`, `frontend/src/pages/farmer/BillDetail.tsx`, `frontend/src/pages/owner/Payments.tsx`, `frontend/src/main.tsx`, `frontend/src/{api/*,i18n/*}`, `frontend/src/test/outbox.test.ts`, `backend/apps/bookings/views.py` + new `backend/apps/core/sync.py` (for `POST /api/sync`), backend tests.

**Tasks:**
1. Section 10.5 exactly (manifest, icons — generate simple PNG icons with a water-drop glyph using a script, persister, outbox, sync, banner).
2. Backend `POST /api/sync`: processes actions in order, each in its own transaction, same services as the normal endpoints, idempotent by `client_uuid`, returns per-action results; `source="offline_sync"`.
3. TurnControl and BillDetail use the outbox when offline; the timer continues from local events.
4. Tests: backend sync (ordering, duplicates, one failing action doesn't block others), vitest for outbox ordering and state update.

**Out of scope:** push notifications, background sync API.

**Acceptance checklist:**
- [ ] Lighthouse/DevTools shows the app installable; works after reload in airplane mode (shell + cached data).
- [ ] Owner goes offline (DevTools → Offline), Pauses and Resumes, goes online → events synced, bill correct, event `source=offline_sync`.
- [ ] Re-sending the same outbox does not duplicate events.
- [ ] Commit `phase 11: pwa offline`.

**Stop and report.**

---

### Phase 12 — i18n polish, responsive and accessibility pass

**Goal:** the whole app reads naturally in Bangla and English and looks right from 360 px to desktop.

**Files allowed:** `frontend/src/**` (UI and i18n only, no API changes), `frontend/src/test/i18n.test.ts`.

**Tasks:**
1. Audit every page for hard-coded strings; complete `bn.json` and `en.json`; vitest checks identical key sets.
2. Bangla numerals, dates (`১২ ডিসেম্বর`), taka, durations everywhere in bn mode.
3. Responsive check of every page at 360, 768, 1280 px; tables → cards on mobile; no horizontal scroll.
4. Accessibility: labels on inputs, focus states, `aria-live` on the timer status, colour + text for statuses, buttons ≥ 44 px.
5. Empty states and loading skeletons for every list; friendly error toasts from `error.<code>`.
6. A "How billing works" page/modal listing R1–R12 in plain Bangla/English (linked from bills).

**Out of scope:** new features.

**Acceptance checklist:**
- [ ] Key-parity test passes; no English visible in bn mode except codes and brand.
- [ ] Screenshots (describe) of Home, Book, TurnControl, BillDetail, Dues at 360 px and 1280 px are clean.
- [ ] Commit `phase 12: i18n and responsive polish`.

**Stop and report.**

---

### Phase 13 — Seed data, demo script, README, CI

**Goal:** one command creates a believable demo; README meets AppQuest needs.

**Files allowed:** `backend/apps/core/management/commands/seed_demo.py`, backend tests, `docs/demo-script.md`, `README.md`, `.github/workflows/ci.yml`.

**Tasks:**
1. `python manage.py seed_demo [--reset]` (refuses when `DJANGO_DEBUG=0` and `APPLINK_MODE=live` unless `--force`):
   - Admin `8801900000000` with password `DEMO_ADMIN_PASSWORD`.
   - Owner **Rahim Mia** `8801912000001`, bn, Subscription `REGISTERED`; pump "রহিম মিয়ার পাম্প", Sherpur, Bogura, electric, ৳100/h, 120 min, 06:00–18:00, season 2026-12-01 → 2027-05-31.
   - Farmers (all bn, OTP-verified): **Karim** `8801912000002` (plots "উত্তর জমি" 66 dec default, "দক্ষিণ জমি" 50 dec), **Salma Begum** `8801412000003` (1 plot 33 dec), **Jamal** `8801912000004`, **Rina** `8801412000005`, **Habib** `8801712000006` (non-Banglalink, to show the warning).
   - Past 10 days: ~12 completed turns with bills in every status (accepted, auto_accepted, disputed, adjusted, kept, pending), some with power-cut pauses, payments cash and bKash, one farmer_claimed payment, one no_show, one removed.
   - Today: one completed turn (Karim's power-cut example, ৳150 pending), one confirmed upcoming slot, one requested slot (Salma), so the demo can run live.
   - Matching SMS history in `SmsMessage`.
2. `docs/demo-script.md`: the 2-minute video plan from the proposal Appendix F mapped to exact clicks, numbers and SMS commands (two browser windows side by side: owner and farmer; `/dev/sms` in a third).
3. README: what it is, Applink APIs used and where in code, architecture diagram (mermaid), setup (backend, frontend, env), running jobs, demo logins (numbers + OTP 123456 in mock), SMS commands, mock vs live, the OTP-subscription risk, known limitations (Banglalink-only), open-source libraries with licences, AI tools used (Claude Code) and how, AppQuest declaration placeholders.
4. CI: GitHub Actions running backend `pytest` and frontend `npm ci && npm run build && npm test -- --run`.
5. Test: `seed_demo` runs twice with `--reset` without errors and the ledger totals are consistent.

**Acceptance checklist:**
- [ ] Fresh clone → follow README → seeded demo works in < 10 minutes.
- [ ] Demo script can be performed end-to-end without editing data.
- [ ] Commit `phase 13: seed, demo, readme`.

**Stop and report.**

---

### Phase 14 — Deploy (host-agnostic backend, Neon, Vercel)

**Goal:** a public HTTPS demo: frontend on Vercel, DB on Neon, backend on a host with a static outbound IP.

**Files allowed:** `backend/{Dockerfile,Procfile,gunicorn.conf.py,.dockerignore}`, `backend/config/settings.py` (production hardening only), `frontend/vercel.json`, `docs/deploy.md`, `deploy/` (new folder: `nginx/panipala.conf`, `systemd/panipala.service`, `systemd/panipala-jobs.service`).

**Tasks:**
1. Production settings when `DJANGO_DEBUG=0`: `SECURE_PROXY_SSL_HEADER`, secure cookies, HSTS (short), `ALLOWED_HOSTS`/`CORS`/`CSRF_TRUSTED_ORIGINS` from env, `STATIC_ROOT` + whitenoise, `conn_max_age=60` and `ssl_require` for Postgres, logging to stdout.
2. `gunicorn.conf.py` (`bind 0.0.0.0:8000`, workers `2*CPU+1` capped at 4, timeout 30). `Procfile`: `web: gunicorn config.wsgi` and `worker: python manage.py run_jobs --loop 60`. `Dockerfile` (python:3.12-slim, non-root user, collectstatic at build, `CMD gunicorn`).
3. `docs/deploy.md` with three sections:
   - **Neon:** create project (region Singapore), copy the **pooled** connection string into `DATABASE_URL` with `sslmode=require`, run `python manage.py migrate` and `seed_demo` from your machine or the server.
   - **Vercel:** root `frontend/`, build `npm run build`, output `dist`, env `VITE_API_BASE_URL=https://api.<domain>`, `VITE_DEV_TOOLS=1` for the demo; `vercel.json` SPA rewrite to `/index.html`.
   - **DigitalOcean droplet (recommended for the static IP):** Ubuntu 24.04, Singapore region, 1 GB; create a non-root user, ufw (22, 80, 443), install Python 3.12 + Nginx + certbot, clone repo, venv, `.env`, `systemd` services for Gunicorn and the jobs loop, Nginx reverse proxy (`deploy/nginx/panipala.conf`, `client_max_body_size 1m`, `proxy_set_header X-Forwarded-For/Proto`), `certbot --nginx -d api.<domain>`. Note: **the IP to give Applink is the IP your server uses for outbound requests.** On DigitalOcean this is the droplet's own public IPv4 (static while the droplet exists); a Reserved IP is inbound-only unless you route outbound through its anchor IP — verify with `curl https://api.ipify.org` on the server. If no domain is available, a free `<ip>.sslip.io` name can be used for Let's Encrypt.
   - **Other hosts:** the Docker image runs anywhere; the host must give a fixed outbound IP for Applink.
   - Applink callback URLs to register: `https://api.<domain>/api/applink/sms/receive/?token=…`, `…/sms/report/?token=…`, `…/subscription/notify/?token=…`.
4. Smoke-test checklist in `docs/deploy.md` (health, login with mock OTP, one booking, one turn, bill, SMS inbox).

**Out of scope:** Kubernetes, autoscaling, paid monitoring.

**Acceptance checklist:**
- [ ] `docker build` succeeds locally; `DJANGO_DEBUG=0 python manage.py check --deploy` has no errors (warnings listed in the report).
- [ ] Deployed frontend talks to deployed backend over HTTPS; PWA installs from the Vercel URL.
- [ ] Commit `phase 14: deploy`.

**Stop and report** (include the live URLs and anything Alice must click in DigitalOcean/Neon/Vercel herself).

---

### Phase 15 — Switch to live Applink (only when credentials and IP whitelisting are ready)

**Goal:** the same app works against the real Applink API with `APPLINK_MODE=live`.

**Files allowed:** `backend/apps/applink/{live.py,webhooks.py,tests/}`, `backend/apps/smsbot/parser.py` (keyword handling only), `docs/applink.md`, `README.md`, `backend/.env.example`.

**Tasks:**
1. Alice sets `APPLINK_MODE=live`, `APPLINK_APP_ID`, `APPLINK_PASSWORD`, `APPLINK_SMS_SOURCE_ADDRESS`, `APPLINK_WEBHOOK_SECRET` on the server (never in git or chat) and registers the callback URLs in the Applink portal.
2. Add `python manage.py applink_check --phone 8801XXXXXXXXX` that does: OTP request (prints referenceNo/statusCode), optional `--otp` verify, one SMS send, subscription charging info, base size. Prints `ApplinkCallLog` rows. Never prints the password.
3. Resolve each `TODO(applink)` using the real responses: tel format, encoding/Bangla, keyword stripping, report matching key, subscription status values, OTP meta fields, whether verify returns `REGISTERED`. Update `docs/applink.md` with what was observed (dates, codes).
4. If OTP verify activates a paid subscription for farmers: configure the separate OTP app (`APPLINK_OTP_APP_ID/PASSWORD`) and document it.
5. Keep mock-mode tests green; add tests for any new parsing.

**Out of scope:** new features.

**Acceptance checklist:**
- [ ] Real Banglalink phone receives OTP and logs in; receives a bill SMS; `PANI OK <code>` from the phone accepts the bill; owner subscribe → notify `REGISTERED` received.
- [ ] All `TODO(applink)` resolved or explicitly listed as still open.
- [ ] Commit `phase 15: live applink`.

**Stop and report.**

---

*End of master prompt.*
