# PaniPala (পানি পালা)

**Fair turns and fair bills for shallow irrigation pumps in Bangladesh.**

In a Boro season, 5–20 farmers share one shallow pump. Turns are arranged by phone and memory, and power
cuts in the middle of a turn lead to arguments about how many hours to pay for. PaniPala is a Bangla-first
web app that you can install on a phone (a PWA):

- **Farmers** book a slot, watch their turn live and accept or dispute the bill. They can do all of it by
  plain SMS too.
- **Pump owners** confirm bookings, run each turn with **Start / Pause / Resume / Stop**, and keep one ledger
  of bills and payments.
- **The bill is computed, not argued:** billed minutes × the hourly rate locked when the booking was
  confirmed. Paused time (power cut, pump fault) is never billed.

It is built on three **Applink** APIs (OTP, SMS, Subscription) for AppQuest. It runs fully in **mock mode**
until live Applink credentials arrive.

| | |
|---|---|
| Spec (binding) | [docs/MASTER_PROMPT.md](docs/MASTER_PROMPT.md) |
| Progress per phase | [docs/PROGRESS.md](docs/PROGRESS.md) |
| API contract | [docs/api.md](docs/api.md) |
| Applink notes | [docs/applink.md](docs/applink.md) |
| SMS commands | [docs/sms-commands.md](docs/sms-commands.md) |
| 2-minute demo script | [docs/demo-script.md](docs/demo-script.md) |

## Contents

1. [Quick start (about 10 minutes)](#quick-start-about-10-minutes)
2. [Demo logins](#demo-logins)
3. [Applink APIs used, and where](#applink-apis-used-and-where)
4. [Architecture](#architecture)
5. [Fair-billing rules](#fair-billing-rules)
6. [SMS commands](#sms-commands)
7. [Scheduled jobs](#scheduled-jobs)
8. [Mock mode and live mode](#mock-mode-and-live-mode)
9. [Environment variables](#environment-variables)
10. [Tests and CI](#tests-and-ci)
11. [Known limitations and risks](#known-limitations-and-risks)
12. [Open-source libraries](#open-source-libraries)
13. [AI tools used](#ai-tools-used)
14. [AppQuest declaration](#appquest-declaration)

## Quick start (about 10 minutes)

**Requirements:** Python 3.12 or 3.13, Node.js 20+ (developed on Node 24) and npm. Nothing else: the local
database is SQLite and Applink is mocked.

### 1. Backend: Django API on port 8000

Windows (PowerShell):

```powershell
cd backend
py -3.13 -m venv .venv            # or py -3.12
.\.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py seed_demo        # demo pump, farmers, 10 days of history, today's turns
python manage.py runserver        # http://localhost:8000/api/health/
```

macOS / Linux:

```bash
cd backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

### 2. Frontend: React PWA on port 5173 (second terminal)

```bash
cd frontend
npm install
cp .env.example .env.local        # Windows: copy .env.example .env.local
npm run dev                       # http://localhost:5173
```

Open http://localhost:5173, log in as Rahim Mia (`01912000001`) with code `123456`, and open
http://localhost:5173/dev/sms in a second tab to see every SMS.

### 3. Reset the demo at any time

```bash
python manage.py seed_demo --reset
```

- **Uses:** the reset deletes the demo users and everything that belongs to them, then rebuilds the demo in
  about 3 seconds. Other accounts, such as your own superuser, are kept.
- **Best time to seed:** in the morning (after 08:12 Dhaka time). Seeded after 17:30,
  Karim's upcoming turn moves to tomorrow.
- **Safety:** the command refuses to run when `DJANGO_DEBUG=0` and `APPLINK_MODE=live` (unless you pass
  `--force`). It always seeds through the mock adapter, so the demo numbers never get a real SMS.

> **Your own data.** `db.sqlite3` is not in git, and nobody should share it: it holds password hashes. Each
> developer runs `migrate` and `seed_demo` and gets the same demo. For a personal admin account, run
> `python manage.py createsuperuser`; it asks for a phone number and a password.

## Demo logins

In mock mode the OTP is always **`123456`**, and every SMS (OTP, bills, reminders, replies) appears at
**http://localhost:5173/dev/sms**.

| Role | Name | Phone | Seeded story |
|---|---|---|---|
| Admin | PaniPala Admin | `01900000000` | Logs in at **/admin-login** with `DEMO_ADMIN_PASSWORD` from `backend/.env`. |
| Owner | Rahim Mia | `01912000001` | Pump "রহিম মিয়ার পাম্প", Sherpur, Bogura. Electric, ৳100/h, 2-hour slots 06:00–18:00. Owner Plan `REGISTERED`. |
| Farmer | Karim | `01912000002` | Two plots (উত্তর জমি 66 dec, দক্ষিণ জমি 50 dec). Today's power-cut turn (06:02 → 08:07, 35 min paused) = **90 min = ৳150, pending**. He also has a confirmed turn later today. |
| Farmer | Salma Begum | `01412000003` | Waiting for the owner on a booking request for today. She sent an "I paid" bKash claim. |
| Farmer | Jamal | `01912000004` | One bill kept after a dispute, one open dispute, partly paid. |
| Farmer | Rina | `01412000005` | Paid by bKash; one no-show; one booking removed for pump repair. |
| Farmer | Habib | `01712000006` | A Robi number: the app warns that Applink only serves Banglalink. He has a pending bill and got a dues reminder. |

The past 10 days hold 12 completed turns with bills in every status (accepted, auto-accepted, disputed,
adjusted, kept, pending), cash and bKash payments, and the matching SMS history.

## Applink APIs used, and where

All Applink traffic goes through one interface, `ApplinkClient`, with a mock adapter and a live adapter.
Every call and every webhook is logged in `ApplinkCallLog` with the password masked (Django admin →
Applink call logs).

| Applink API | Used for | Code |
|---|---|---|
| **OTP** `POST /otp/request`, `POST /otp/verify` | Phone login and sign-up for farmers and owners | `backend/apps/applink/live.py`, `backend/apps/accounts/services.py` (`request_otp`, `verify_otp`) |
| **SMS** `POST /sms/send` | Bills, booking updates, turn alerts, reminders, replies to SMS commands | `backend/apps/notifications/services.py` (`send_sms`), templates in `backend/apps/notifications/templates.py` |
| **SMS receive** (webhook) `POST /api/applink/sms/receive/` | Incoming SMS commands (`PANI …`) | `backend/apps/applink/webhooks.py` → `backend/apps/smsbot/` |
| **SMS delivery report** (webhook) `POST /api/applink/sms/report/` | Delivery status for each sent SMS | `backend/apps/applink/webhooks.py` |
| **Subscription** `POST /subscription/send`, `getSubscriberChargingInfo`, `query-base` | The ৳50/month **Owner Plan**. A pump takes bookings only while its owner's plan is `REGISTERED`. | `backend/apps/subscriptions/services.py` |
| **Subscription notify** (webhook) `POST /api/applink/subscription/notify/` | Applink tells us when a plan starts or stops | `backend/apps/applink/webhooks.py` → `subscriptions.services.apply_notify` |

- **Adapters:** `backend/apps/applink/base.py` (interface), `mock.py`, `live.py` and `client.py`
  (`get_client()` picks the adapter by `APPLINK_MODE`).
- **Request bodies:** `backend/apps/applink/payloads.py`.
- **Webhook protection:** each webhook requires `?token=APPLINK_WEBHOOK_SECRET`, optionally an IP from
  `APPLINK_ALLOWED_IPS`, and (in live mode) the right `applicationId`.

## Architecture

```mermaid
flowchart LR
    subgraph Phone["Farmer / owner phone"]
        PWA["React PWA<br/>(Bangla / English, offline outbox)"]
        FP["Feature phone<br/>(SMS only)"]
    end

    subgraph Backend["Django + DRF API"]
        API["REST API /api/*<br/>JWT auth"]
        SVC["services.py<br/>(all writes, audit log)"]
        SM["bookings/state.py<br/>(booking state machine)"]
        ENG["billing/engine.py<br/>(pure billing engine)"]
        BOT["smsbot<br/>(SMS commands)"]
        JOBS["run_jobs<br/>(6 periodic jobs)"]
        AL["applink client<br/>(mock | live)"]
    end

    DB[("PostgreSQL (Neon)<br/>or SQLite locally")]
    APPLINK["Applink<br/>OTP / SMS / Subscription"]

    PWA -- "HTTPS + JWT, 5 s polling" --> API
    API --> SVC --> SM --> ENG
    SVC --> DB
    JOBS --> SVC
    SVC -- "send SMS, subscribe" --> AL
    API -- "OTP request / verify" --> AL
    AL <--> APPLINK
    FP -- "PANI OK AB23" --> APPLINK
    APPLINK -- "webhooks: sms receive, report, subscription notify" --> BOT
    BOT --> SVC
```

### How the backend is organised

- **One place for each kind of change:**
  - Every write goes through a `services.py` function inside a transaction, and each change writes an
    append-only `AuditLog` row.
  - Only `bookings/state.py` changes a booking's status.
  - `billing/engine.py` is pure Python (no database, no clock). The frontend has the same engine in
    `frontend/src/lib/billing.ts`, and both are tested against one shared file, `shared/billing_cases.json`.
- **Money, time and phone numbers:** money is integer taka; time is Asia/Dhaka; phones are stored as
  `8801XXXXXXXXX`.
- **Live screens:** they refresh by polling every 5 seconds (no websockets).
- **Offline:** turn events, bill answers and payments made offline wait in an IndexedDB outbox. They are sent
  to `POST /api/sync/` in order when the phone is back online, and each carries an id so a resend never
  duplicates it.

### Layout

```
backend/   Django project (config/) and apps/: core, accounts, pumps, bookings, billing,
           notifications, applink, subscriptions, dashboard, smsbot
frontend/  React + Vite + TypeScript + Tailwind v4 PWA (src/pages, src/components, src/api, src/offline, src/i18n)
shared/    billing_cases.json and season_cases.json: the billing test cases both engines must pass
docs/      spec, API contract, Applink notes, SMS commands, demo script, progress log
```

## Fair-billing rules

The full rules (R1–R12) are in the app at **/rules** ("How billing works") and in `docs/MASTER_PROMPT.md`.
The main ones:

| Rule | What it says |
|---|---|
| Billed time | Billed minutes = whole minutes of **running** time. Paused time is never billed. |
| Amount | minutes × rate / 60, rounded half up, in whole taka. Example: 90 min at ৳100/h = **৳150**. |
| Rate lock | The rate is locked when the owner confirms the booking. A later rate change doesn't affect it. |
| Long pause | A pause longer than 60 minutes stops the turn automatically. The farmer's next request within 7 days gets priority. |
| Bills nobody answers | A reminder SMS goes out after 24 hours, and the bill is auto-accepted after 72 hours. |
| Disputes | The farmer can claim fewer minutes. The owner either accepts the claim (example: 80 min → ৳133) or keeps the bill with a note. |

## Billing modes

Each pump has a **billing mode**, chosen by its owner. **Per hour** is the fair-billing flow above: one bill per
turn for the minutes the pump actually ran. **Per bigha (season)** is how most villages pay today: when the owner
accepts a plot's first turn, a season plan fixes the plot size and the rate per bigha (rules R13–R17, in the app
at /rules). The charge is area × rate per bigha (1 bigha = 33 decimal), split into 1–3 installment bills that go
through the same accept/dispute, reminder, auto-accept, ledger and dues flow; the farmer can dispute the plot
size. Turns are booked and run the same way in both modes and every turn keeps its run record (minutes run,
minutes paused), so a farmer who says "my field got less water" has proof, and the season page shows hours per
bigha. New endpoints: `GET /api/agreements/`, `GET /api/agreements/{id}/`; `PATCH /api/pumps/{id}/` takes
`billing_mode`, `bigha_rate`, `installments` (full list in [docs/api.md](docs/api.md)). Spec:
[docs/BIGHA_MODE.md](docs/BIGHA_MODE.md).

Roadmap (not built): crop-share payment (১/৪ or ১/৩ of the harvest), regional bigha sizes other than 33 decimal,
cancelling a season plan from the app, mixing modes inside one pump in one season, and per-bigha rates that
differ by plot.

## SMS commands

Send them to the Applink short code, starting with the keyword `PANI`. Bangla digits work too.

| Who | Command | Does |
|---|---|---|
| Anyone | `PANI HELP` | Lists the commands for your role |
| Farmer | `PANI SLOT 14` | Free slots on the 14th |
| Farmer | `PANI BOOK 14 3` | Books slot 3 on the 14th |
| Farmer | `PANI CANCEL K4P1` | Cancels a booking (up to 2 hours before the slot) |
| Farmer | `PANI STATUS` | Your next booking |
| Farmer | `PANI OK AB23` | Accepts bill AB23 |
| Farmer | `PANI NO AB23 80` | Disputes bill AB23 and claims 80 minutes (for a season bill: claims 80 decimal of land) |
| Farmer | `PANI DUE` | What you owe at each pump |
| Owner | `PANI LIST` | Today's turns |
| Owner | `PANI START K4P1` | Starts a turn |
| Owner | `PANI PAUSE CUT` | Pauses the running turn (`CUT`, `FAULT`, `FARMER`, `OTHER`) |
| Owner | `PANI RESUME`, `PANI STOP` | Resumes or stops the running turn. `STOP` replies with the bill code and amount. |

Try them in mock mode at **/dev/sms → Simulate incoming SMS**. The full reference is
[docs/sms-commands.md](docs/sms-commands.md).

## Scheduled jobs

```bash
python manage.py run_jobs            # run all jobs once and print the counts
python manage.py run_jobs --loop 60  # keep running every 60 s (use this on a server)
```

Every job can safely run any number of times; a second run changes nothing.

| Job | What it does |
|---|---|
| Next-turn alerts | SMS to the farmer about 15 minutes before a turn |
| Pause limit | Stops a turn paused for more than 60 minutes |
| Overrun alerts | Tells the owner when a turn runs more than 30 minutes past its expected end |
| Bill reminders | Reminder after 24 hours for an unanswered bill |
| Auto-accept | Accepts bills still unanswered after 72 hours |
| SMS retry | Resends failed SMS, up to 3 times each |

In development you can also press **Run jobs now** on `/dev/sms`.

## Mock mode and live mode

| | `APPLINK_MODE=mock` (default) | `APPLINK_MODE=live` |
|---|---|---|
| OTP | Always `123456`; the OTP SMS appears in `/dev/sms` | Applink sends a real OTP (Banglalink numbers only) |
| SMS | Stored and shown in `/dev/sms`; delivery = `DELIVERED` | Sent through Applink; delivery reports come back by webhook |
| Owner Plan | Subscribe gives `REGISTERED` at once (`MOCK_SUBSCRIPTION_AUTO_CONFIRM=1`) | Applink charges ৳50/month and confirms by webhook |
| Dev tools | `/dev/sms`, the simulators and Run jobs (with `DEV_TOOLS_ENABLED=1`) | Turn off with `DEV_TOOLS_ENABLED=0` and `VITE_DEV_TOOLS=0` |

Going live needs `APPLINK_APP_ID`, `APPLINK_PASSWORD`, the server's static IP whitelisted by Applink, and
the three webhook URLs registered with `?token=APPLINK_WEBHOOK_SECRET`. The steps are in
`docs/MASTER_PROMPT.md` (Phase 15).

## Environment variables

- **Backend:** `backend/.env`, from `backend/.env.example`. The main ones are listed below; all keys are
  explained in `docs/MASTER_PROMPT.md` section 3.3.
- **Frontend:** `frontend/.env.local` holds `VITE_API_BASE_URL`, `VITE_POLL_MS` and `VITE_DEV_TOOLS`.

| Variable | Meaning |
|---|---|
| `DJANGO_SECRET_KEY` | Use a long random value outside local development, e.g. `python -c "import secrets; print(secrets.token_urlsafe(50))"` |
| `DJANGO_DEBUG` | `1` locally, `0` in production |
| `DATABASE_URL` | `sqlite:///db.sqlite3` locally; the Neon pooled URL with `sslmode=require` in production |
| `APPLINK_MODE` | `mock` or `live` |
| `APPLINK_APP_ID` / `APPLINK_PASSWORD` | Applink app credentials (live only). **Only in `.env`, never in git or chat.** |
| `APPLINK_OTP_APP_ID` / `APPLINK_OTP_PASSWORD` | Optional separate Applink app used only for login OTP (see the risks section) |
| `APPLINK_WEBHOOK_SECRET` | Token every Applink webhook must carry |
| `APPLINK_ALLOWED_IPS` | Optional list of IPs allowed to call the webhooks |
| `SMS_KEYWORD` / `SMS_KEYWORD_REQUIRED` | `PANI` / `1` |
| `SUBSCRIPTION_REQUIRED` | `1`: a pump takes bookings only while its owner's plan is active |
| `DEV_TOOLS_ENABLED` | `1` turns on `/api/dev/*` (the `/dev/sms` page) |
| `DEMO_ADMIN_PASSWORD` | Password of the seeded admin `01900000000`. Change it before a public demo. |

Only `.env.example` files are committed. Never commit `.env`, `.env.local` or `db.sqlite3`.

## Tests and CI

```bash
cd backend && pytest -q                         # about 530 tests: models, rules, API, SMS, jobs, seed
cd frontend && npm test -- --run && npm run build
```

GitHub Actions (`.github/workflows/ci.yml`) runs both on every push and pull request.

## Known limitations and risks

- **Banglalink only (Applink):** Applink OTP, SMS and Subscription work only for Banglalink numbers
  (019/014). People on other operators can use the app in mock mode, but in live mode they can't receive an
  OTP or SMS. The app warns them when they register.
- **The OTP-subscription risk:** Applink's documentation says a successful OTP verification may activate
  the app's paid subscription for that number. If so, farmers who only log in could be charged. The
  mitigation is built in:
  - `APPLINK_OTP_APP_ID` / `APPLINK_OTP_PASSWORD` can point to a separate free Applink app used only for
    login, while the paid Owner Plan uses `APPLINK_APP_ID`.
  - Every OTP verification stores the `subscriptionStatus` Applink returned
    (`OtpRequest.applink_subscription_status`), so it can be detected.
  - This must be confirmed with Applink before going live.
- **Open Applink questions:** points the Applink documentation leaves unclear are marked `TODO(applink)` in
  the code and listed in `docs/applink.md`. Examples: Bangla encoding, the `tel:` format, whether the `PANI`
  keyword is stripped, and the pending subscription status values.
- **Polling, not push:** live screens refresh every 5 seconds. There are no push notifications; SMS covers
  the important events.
- **One clock:** times come from the server. Offline events use the phone's clock, limited to at most
  2 minutes in the future, and flagged if they are more than 12 hours off.
- **No real payments:** bKash payments are recorded by TrxID; the app doesn't connect to bKash.

## Open-source libraries

Versions are the ones installed and pinned in `backend/requirements.txt` and `frontend/package-lock.json`.

**Backend (Python)**

| Library | Version | Licence |
|---|---|---|
| Django | 5.2.20 | BSD-3-Clause |
| Django REST framework | 3.18.3 | BSD-3-Clause |
| djangorestframework-simplejwt | 5.5.1 | MIT |
| django-cors-headers | 4.9.0 | MIT |
| dj-database-url | 3.1.2 | BSD-3-Clause |
| python-dotenv | 1.2.4 | BSD-3-Clause |
| WhiteNoise | 6.12.0 | MIT |
| Gunicorn | 27.0.1 | MIT |
| Requests | 2.34.2 | Apache-2.0 |
| psycopg (3) | 3.3.10 | LGPL-3.0-only |
| tzdata | 2026.6 | Apache-2.0 |
| pytest | 9.2.0 | MIT |
| pytest-django | 4.14.0 | BSD-3-Clause |
| time-machine | 3.6.0 | MIT |

**Frontend (JavaScript / TypeScript)**

| Library | Version | Licence |
|---|---|---|
| React, React DOM | 19.3.1 | MIT |
| React Router | 7.18.7 | MIT |
| TanStack Query | 5.108.7 | MIT |
| i18next | 27.2.12 | MIT |
| react-i18next | 18.0.3 | MIT |
| Dexie (IndexedDB) | 4.4.7 | Apache-2.0 |
| Tailwind CSS (+ @tailwindcss/vite) | 4.3.5 | MIT |
| Vite | 8.4.2 | MIT |
| vite-plugin-pwa | 2.0.0 | MIT |
| Workbox (workbox-window) | 7.4.1 | MIT |
| Noto Sans Bengali (@fontsource) | 5.3.1 | OFL-1.1 |
| Vitest | 5.1.2 | MIT |
| TypeScript | 7.0.2 | Apache-2.0 |
| oxlint | 1.97.0 | MIT |

## AI tools used

- **Claude Code** (Anthropic) was the coding assistant for this project. The team wrote the specification
  (`docs/MASTER_PROMPT.md`): the product, the data model, the fair-billing rules, the Applink integration
  and a phase-by-phase plan.
- **How it was used:** Claude Code implemented the plan one phase at a time (Phases 0–13). After each phase
  it ran the full backend and frontend tests and recorded its assumptions in `docs/PROGRESS.md`, and the
  team reviewed and approved the phase before the next one started.
- **What stayed with the team:**
  - The product and design decisions, and the billing rules.
  - Testing the app by hand.
  - All Applink credentials, which never go into chat or git.
- **Checks on the work:** the billing logic is covered by shared test cases (`shared/billing_cases.json`)
  that both the Python and TypeScript engines must pass, and by more than 500 automated tests.

## AppQuest declaration

> Fill in before submission.

| | |
|---|---|
| Team name | _[team name]_ |
| Team members | _[name — role]_ |
| Contact | _[email / phone]_ |
| Applink app ID | _[APP_ID, once issued — not the password]_ |
| Live demo URL | _[https://…, after Phase 14]_ |
| Demo video | _[link]_ |
| Repository | _[GitHub URL]_ |
| Declaration | _We declare that this submission is our own work, built for AppQuest. The open-source libraries and AI tools used are listed above._ |
