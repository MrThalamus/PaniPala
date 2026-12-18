# PaniPala — Add-on Prompt: Per-bigha (season) billing mode

> Version 1.0 · 18 Dec 2026 · Add-on to `docs/MASTER_PROMPT.md` (fair-billing rules R1–R12).
> Adds rules **R13–R17**. Hourly billing stays exactly as it is.

---

## 0. Alice-র জন্য (কীভাবে ব্যবহার করবেন)

1. এই ফাইলটা রিপোর `docs/BIGHA_MODE.md` হিসেবে রাখুন।
2. Claude Code খুলে পাঠান:
   > Read `docs/BIGHA_MODE.md` completely. Do **Step 1 only** (inspect the repo and give me the plan). Then stop and wait.
3. প্ল্যান ঠিক থাকলে: `Step 1 approved. Do Step 2 only.` এভাবে Step 2, 3, 4, 5 একটা একটা করে করান। প্রতিটা Step শেষে সে মাস্টার প্রম্পটের "Stop and report" ফরম্যাটে রিপোর্ট দেবে।
4. মাঝে `/clear` দিতে পারেন। `docs/PROGRESS.md`-এ সে অগ্রগতি লিখে রাখবে।
5. সময় কম থাকলে কাট লিস্ট দেখুন (সেকশন 9)। একদম ন্যূনতম: Step 2, 3 আর Step 4-এর পাম্প ফর্ম, বিল পেজ, টার্ন পেজ।

মূল আইডিয়া এক লাইনে: পাম্প মালিক প্রতিটা পাম্পের জন্য বিলিং মোড বেছে নেবেন, **ঘণ্টা প্রতি** অথবা **বিঘা প্রতি (সিজন)**। বিঘা মোডে বিল = জমির মাপ × বিঘার রেট, কিস্তিতে লেজারে উঠবে। বুকিং, Start/Pause/Stop টাইমার আর SMS দুই মোডেই একই। বিঘা মোডেও প্রতিটা পালায় কতক্ষণ পানি চলেছে তার রেকর্ড থাকবে, যেটা "আমার জমিতে কম পানি পড়েছে" ঝগড়ায় প্রমাণ।

---

## 1. Instructions to Claude Code (read first)

- The app is **already built** from `docs/MASTER_PROMPT.md`. The real code may differ from that spec (renamed fields, extra files, cut features listed in `docs/PROGRESS.md`). **The repository is the source of truth.** Where this file names a model, field, endpoint, file or i18n key, map it to what actually exists and tell me the mapping in Step 1. Do not rename existing things to match this file.
- Follow `CLAUDE.md` (services hold business logic, `DomainError` codes, integer taka, `TextChoices`, append-only events, identical `bn.json`/`en.json` key sets, no hard-coded UI strings).
- **Do not break hourly mode.** Every existing test, including all cases in `shared/billing_cases.json`, must still pass with no change to their expected values. Run the full backend and frontend test suites before Step 2 (record the baseline) and at the end of every step.
- Existing pumps, bookings and bills must keep working after `migrate` with no manual step: everything defaults to hourly.
- Work one step at a time. At the end of each step, use the "Stop and report" format from `docs/MASTER_PROMPT.md` section 11, update `docs/PROGRESS.md`, commit, and **stop**.
- If something here conflicts with how the code really works, choose the smallest change that keeps these rules, and list it under "Assumptions and deviations".

---

## 2. Product rules (implement exactly)

Owners pick a billing mode per pump:

- `hourly` (default, existing): bill per turn = billed minutes × hourly rate (R1–R12 unchanged).
- `per_bigha`: one **season agreement** per plot per season. Charge = plot area × rate per bigha, split into 1–3 installments. Turns are booked and run exactly as before, but a finished turn creates **no money bill**; it creates a **run record** (minutes run, minutes paused, events) that both sides can see.

| # | Rule | Exact behaviour in code |
|---|---|---|
| R13 | Mode per pump | `Pump.billing_mode` ∈ `hourly`, `per_bigha` (default `hourly`). Each booking copies the pump's mode **at confirm** into `Booking.billing_mode`, like the R3 rate lock. A pump may switch mode only when it has no `active` season agreement for its current season and no `confirmed`/`running`/`paused` booking, else 409 `billing_mode_locked`. Changing `bigha_rate` or `installments` is always allowed and affects only agreements created later. |
| R14 | Season agreement and rate lock | When the owner confirms a booking at a `per_bigha` pump and no agreement exists for (pump, plot, pump.season_start), create `SeasonAgreement` in the same transaction with `area_decimal = plot.area_decimal`, `bigha_rate = pump.bigha_rate`, `installments = pump.installments`. Area and rate are locked from then on; later plot or pump edits never change this agreement. Plot area must be ≥ 1 decimal, else 409 `plot_area_missing`. Later bookings of the same plot that season link to the same agreement and add no charge. |
| R15 | Season amount | `season_total = (area_decimal * bigha_rate + 16) // 33` (1 bigha = 33 decimal, integer half-up, same constant the app already uses for plots). 3 bigha (99 decimal) × ৳1500 = ৳4500. Installment split: `base = total // n`; installments 1..n-1 get `base`, installment n gets `total - base*(n-1)`. |
| R16 | Installments are bills | Each installment is a `Bill` with `kind = season`. Installment 1 is issued when the agreement is created. Installment k (k ≥ 2) is due on `season_start + floor((k-1) * season_days / n)` days, where `season_days = (season_end - season_start).days + 1`, and the jobs runner issues it on or after that date. Season bills go through the **same** statuses, reminder (24 h), auto-accept (72 h), ledger, FIFO paid allocation, dues board, dues reminders and payments as hourly bills (R7, R11, 6.5). |
| R17 | Area dispute | On a `pending` season bill the farmer may dispute with `claimed_area_decimal` (1 ≤ claimed < agreement.area_decimal) and `reason`. Owner resolves as for R8: **keep** (note required, status `kept`) or **adjust**: set `agreement.area_decimal = claimed` (keep `original_area_decimal`), recompute `season_total`, recompute this bill (status `adjusted`), and all later installments use the new total. Amount of a non-last installment k = `split(total, n)[k-1]` at the time it is issued or adjusted; the **last** installment = `max(0, total - Σ current amounts of earlier installments)`, so the season always adds up to the agreed total. Already agreed installments are never changed. |

Unchanged in both modes: booking, slots, confirm/remove/cancel/no-show, Start/Pause/Resume/Stop, pause reasons (R4), make-up time and auto-stop at 60 min pause (R5), forgotten-timer alert (R6), offline sync, turn alerts, priority, owner plan gate, SMS alerts. In `per_bigha` mode R1–R3 and R8 do not apply to turns (no per-turn bill); R7, R8-style dispute (as R17), R11 apply to season bills.

Run record evidence: every completed turn in **both** modes stores `run_seconds` and `paused_seconds` on the booking (computed with the existing `compute_bill` engine, rate ignored). For an agreement, show total turns, total run hours and **hours per bigha** (`run_seconds_total / 3600 / (area_decimal / 33)`, one decimal) so a farmer can compare their water with neighbours on the same pump.

---

## 3. Data model changes

Map these to the real models. All new fields nullable or defaulted so existing rows migrate cleanly.

### 3.1 `pumps.Pump`

| Field | Type | Notes |
|---|---|---|
| billing_mode | CharField | `hourly` (default), `per_bigha` |
| bigha_rate | PositiveIntegerField(null) | taka per bigha per season, 1–20000; required when `billing_mode = per_bigha` |
| installments | PositiveSmallIntegerField(default 1) | 1, 2 or 3 |

Validation: in `per_bigha` mode `hourly_rate` is not used; keep the column (keep its current validation if relaxing it is risky, and in that case keep sending the stored value). In `hourly` mode `bigha_rate` may stay set but is ignored.

### 3.2 `bookings.Booking`

| Field | Type | Notes |
|---|---|---|
| billing_mode | CharField(default `hourly`) | copied from pump on confirm (R13) |
| agreement | FK `billing.SeasonAgreement`(null), related_name `bookings` | set on confirm in `per_bigha` mode |
| run_seconds, paused_seconds | PositiveIntegerField(null) | set on stop in both modes |

`locked_rate` stays null for `per_bigha` bookings.

### 3.3 New `billing.SeasonAgreement`

| Field | Type | Notes |
|---|---|---|
| pump, farmer, plot | FK | |
| season_start, season_end | DateField | copied from pump at creation |
| area_decimal | PositiveIntegerField | current (after adjust) |
| original_area_decimal | PositiveIntegerField | never changed |
| bigha_rate | PositiveIntegerField | locked |
| installments | PositiveSmallIntegerField | locked, 1–3 |
| total_taka | PositiveIntegerField | current `season_total` |
| original_total_taka | PositiveIntegerField | |
| status | CharField | `active` (default), `closed` |
| created_by_booking | FK Booking(null) | the confirm that created it |

Constraint: `UniqueConstraint(fields=["pump", "plot", "season_start"], name="uniq_agreement_per_plot_season")`. Status `closed` is set by a job the day after `season_end` (only a label; open bills stay open). No cancel endpoint in this add-on (Django admin can edit; every admin change is audited as usual).

### 3.4 `billing.Bill`

| Field | Type | Notes |
|---|---|---|
| kind | CharField(default `turn`) | `turn`, `season` |
| booking | make OneToOne **nullable** | null for season bills |
| agreement | FK SeasonAgreement(null), related_name `bills` | |
| installment_no, installment_count | PositiveSmallIntegerField(null) | |
| area_decimal | PositiveIntegerField(null) | area used for this bill |
| claimed_area_decimal | PositiveIntegerField(null) | R17 |
| due_date | DateField(null) | |

For season bills: `rate = bigha_rate`, `run_seconds = paused_seconds = billed_minutes = original_minutes = 0`. `UniqueConstraint(fields=["agreement", "installment_no"], condition=Q(kind="season"))`. `CheckConstraint`: `kind="turn"` ⇒ booking not null; `kind="season"` ⇒ agreement and installment_no not null.

### 3.5 Migrations

- Schema migrations per app, plus a **data migration** that backfills `Booking.run_seconds/paused_seconds` from existing bills. Make it reversible (`RunPython(..., reverse_code=noop)`).
- Existing pumps → `hourly`, bookings → `hourly`, bills → `turn`.
- Test that `migrate` from the current schema works on a DB with seeded data (Step 2 report must show this).

---

## 4. Business logic

### 4.1 Engine (`billing/engine.py`, pure, no Django imports)

```python
BIGHA_DECIMALS = 33
def season_total(area_decimal: int, bigha_rate: int) -> int          # (area*rate + 16)//33
def split_installments(total: int, n: int) -> list[int]               # R15
def installment_amount(total: int, n: int, k: int, earlier_amounts: list[int]) -> int   # R17 rule
def installment_due_dates(season_start: date, season_end: date, n: int) -> list[date]  # R16
```

Raise `ValueError` for n ∉ 1..3, negative or zero inputs where not allowed.

Shared vectors in `shared/season_cases.json`, run by pytest and by vitest (frontend `lib/billing.ts` ports the four functions). At least:

| name | input | expect |
|---|---|---|
| three_bigha | area 99, rate 1500, n 2 | total 4500, split [2250, 2250] |
| two_bigha | area 66, rate 1500, n 1 | total 3000, split [3000] |
| odd_area | area 50, rate 1200, n 3 | total 1818, split [606, 606, 606] |
| remainder_last | area 33, rate 1000, n 3 | total 1000, split [333, 333, 334] |
| half_up | area 1, rate 17 → 1; area 1, rate 16 → 0 | totals 1 and 0 |
| small_plot | area 17, rate 1000, n 1 | total 515 |
| adjust_first | area 99→90, rate 1500, n 2, inst 1 disputed | new total 4091; inst 1 = 2045; inst 2 = 2046 |
| adjust_last | area 99→90, rate 1500, n 2, inst 1 accepted at 2250, inst 2 disputed | inst 2 = 1841 |
| due_dates | season 2027-01-01..2027-04-30 (120 days), n 3 | 2027-01-01, 2027-02-10, 2027-03-22 |

Keep `shared/billing_cases.json` unchanged.

### 4.2 Services

- **Confirm** (`bookings` service / `state.transition("confirm")`): if pump is `per_bigha`, set `booking.billing_mode = per_bigha`, require `pump.bigha_rate`, get or create the agreement (R14) with `select_for_update` on the pump to avoid two agreements in a race, link it, and if newly created issue installment 1 (R16) in the same transaction. Audit `agreement.create` and `bill.issue`.
- **Stop**: always compute with the engine and store `run_seconds/paused_seconds` on the booking. If `booking.billing_mode == hourly` → existing bill flow, unchanged. If `per_bigha` → no Bill; notify farmer `turn_recorded` (SMS yes). `turn_next`, `turn_shifted`, auto-stop and priority logic unchanged.
- **Season bill issue** (`billing/season.py`): `issue_installment(agreement, k)` idempotent (unique constraint), computes amount with `installment_amount`, `due_date`, `area_decimal = agreement.area_decimal`, status `pending`, notifies `bill_issued` with `mode=season` params.
- **Dispute / resolve**: branch on `bill.kind`. Turn bills unchanged. Season bills use R17 and error `invalid_claim` for a claim outside 1..area-1. On adjust, update agreement (`area_decimal`, `total_taka`) and this bill (`area_decimal = claimed`, amount by R17), audit both.
- **Mode switch** in pump update service: R13 lock check, error `billing_mode_locked`.
- **Ledger** (`billing/ledger.py`): no formula change; season bills are just bills. Entries get `kind`, `installment_no`, `installment_count` so the UI can label them "Season installment 1/2".
- **Jobs** (`core/jobs.py`): add `issue_season_installments` (active agreements whose next installment's due date ≤ today and not yet issued) and `close_finished_agreements`. Both idempotent; `run_jobs` prints their counts. Existing reminder/auto-accept jobs must pick up season bills with no change (verify with a test).

### 4.3 Notifications and SMS templates

New kind: `turn_recorded` → farmer, SMS yes. Existing kinds `booking_confirmed`, `bill_issued`, `bill_resolved` get a season variant chosen by `params["mode"] == "season"`. Keep every SMS ≤ 2 Unicode segments (add a test that renders each template with long realistic values and checks the segment count). ASCII digits and codes.

```
booking_confirmed_season.bn: PaniPala: {date} {start}-{end} পালা নিশ্চিত। বিঘা চুক্তি {area} শতাংশ x {rate}৳ = {total}৳ (সিজন)। বুকিং {booking_code}
booking_confirmed_season.en: PaniPala: {date} {start}-{end} turn confirmed. Season plan {area} dec x Tk{rate}/bigha = Tk{total}. Booking {booking_code}
bill_issued_season.bn:       PaniPala বিল {code}: {area} শতাংশ x {rate}৳/বিঘা = {total}৳, কিস্তি {k}/{n}: {amount}৳। মানলে: PANI OK {code} । আপত্তি: PANI NO {code} <শতাংশ>
bill_issued_season.en:       PaniPala bill {code}: {area} dec x Tk{rate}/bigha = Tk{total}, part {k}/{n}: Tk{amount}. Reply PANI OK {code} or PANI NO {code} <decimals>
bill_resolved_season.bn:     PaniPala: বিল {code} এখন {area} শতাংশ = {amount}৳ ({result})।
bill_resolved_season.en:     PaniPala: bill {code} is now {area} dec = Tk{amount} ({result}).
turn_recorded.bn:            PaniPala: পালা {booking_code} শেষ। পানি চলেছে {minutes} মি., বিরতি {paused} মি.। বিঘা চুক্তি, আলাদা বিল নেই।
turn_recorded.en:            PaniPala: turn {booking_code} done. Water ran {minutes} min, paused {paused} min. Season plan, no separate bill.
```

If the `booking_confirmed` SMS is normally skipped for active app users, still send the season variant the **first** time an agreement is created, because it states the season charge.

### 4.4 SMS commands (`smsbot/`)

- `PANI NO <billCode> <n>`: for a season bill, `n` = claimed area in **decimal (শতাংশ)**; for a turn bill, minutes as now.
- Owner `PANI STOP` in `per_bigha` mode replies `Stopped. Ran {minutes} min. Season plan, no bill.` (and Bangla equivalent).
- `PANI DUE`, `PANI OK`, `PANI STATUS`, `PANI LIST`, `PANI HELP` work for both modes; update HELP text so it mentions decimals for season bills.

---

## 5. API changes (keep existing keys; only add)

```
Pump      + billing_mode, bigha_rate, installments, billing_mode_locked (bool)
Booking   + billing_mode, agreement_id, run_seconds, paused_seconds,
            season_preview: {area_decimal, bigha_rate, total_taka, has_agreement} | null
            (season_preview only for requested/confirmed bookings at per_bigha pumps; uses current pump rate if no agreement yet)
Live      + billing_mode; estimated_amount_taka = null in per_bigha mode
Bill      + kind, agreement_id, installment_no, installment_count, area_decimal, claimed_area_decimal,
            due_date, season_total_taka (null for turn bills)
            booking_id, booking_code, slot_no are null for season bills; date = issued date
Agreement {id, pump: {id, name}, farmer: UserMini, plot: {id, name}, season_start, season_end, area_decimal,
           original_area_decimal, bigha_rate, installments, total_taka, original_total_taka, billed_taka,
           status, created_at, turns_count, run_seconds_total, hours_per_bigha}
```

| Method & path | Role | Body / query | Response |
|---|---|---|---|
| PATCH `pumps/{id}` | O | + `billing_mode`, `bigha_rate`, `installments` | `Pump`; 409 `billing_mode_locked` |
| GET `agreements` | F (own), O (own pumps) | `?pump=&farmer=&status=` | `Agreement[]` |
| GET `agreements/{id}` | F, O | | `Agreement` + `installments: Bill[]` + `turns: [{booking_id, code, date, slot_no, run_seconds, paused_seconds}]` |
| POST `bills/{id}/dispute` | F | turn bill: `{claimed_minutes, reason}`; season bill: `{claimed_area_decimal, reason}` | `Bill`; 400 `invalid_claim` |
| POST `bills/{id}/resolve` | O | unchanged | `Bill` |

Scoping as everywhere else: 404 outside scope. Update `api/types.ts` to match exactly.

---

## 6. Frontend changes

- **PumpForm** (`/o/pumps/new`, `/o/pumps/:id`): segmented control "Billing" → "Per hour" / "Per bigha (season)". Per-bigha shows "Rate per bigha (৳)" and "Installments" (1/2/3) with a live example ("3 বিঘা = ৳4500, 2 কিস্তি"). When `billing_mode_locked`, the control is disabled with the reason text.
- **Pump cards / search** (farmer): show `৳100/ঘণ্টা` or `৳1500/বিঘা · সিজন`.
- **Book page** (farmer) at a per-bigha pump: card under the plot picker: "If the owner accepts, season charge for this plot: 3 বিঘা × ৳1500 = ৳4500 (2 installments). Later turns this season add no charge." If an agreement already exists for that plot: "Already in season plan."
- **Owner Inbox**: badge with mode; for per-bigha requests show plot area and `season_preview` (new agreement or existing).
- **TurnControl** (owner) and **BookingDetail live** (farmer): in per-bigha mode hide the ৳ estimate, show "Season plan · run time is recorded". Timer, pause reasons and make-up time unchanged.
- **BookingDetail** (completed, per-bigha): "Run record" card: minutes run, minutes paused, event list.
- **Bills list / BillDetail**: season bills labelled "Season installment 1/2"; detail shows plot, area (bigha + decimal), rate per bigha, season total, this installment, due date, earlier installments. Dispute form for season bills asks "Your plot size" using the existing bigha/decimal input and sends `claimed_area_decimal`.
- **Season page** (new): owner `/o/season` (filter by pump): table/cards of agreements with farmer, plot, area, total, billed, paid (from ledger), turns, run hours, hours per bigha. Farmer `/f/season`: their agreements with installments and water log. Add to the More menus.
- **Ledger / Dues**: label season entries; no formula change.
- **How billing works** page: add a "Per bigha (season)" section with R13–R17 in plain Bangla and English, a worked example (3 বিঘা × ৳1500 = ৳4500, 2 installments of ৳2250; dispute to 90 decimal → ৳4091) and one line: "Hourly billing charges only for water actually run; per-bigha is a fixed season price. Both modes keep the same turn record."
- **i18n**: all new strings in `bn.json` and `en.json` (identical keys), e.g. `billing.mode.hourly`, `billing.mode.per_bigha`, `season.*`, `error.billing_mode_locked`, `error.plot_area_missing`, `error.invalid_claim`, `notif.turn_recorded`. Bangla numerals via the existing formatters.
- **Offline**: confirm at a per-bigha pump may run from the outbox like today; the season preview is display-only and can be stale offline. No new offline action types.
- Layout rules unchanged: no horizontal overflow at 360 px, tables become cards below `md`.

---

## 7. Tests (minimum)

Backend (pytest):
1. `shared/season_cases.json` all pass; `shared/billing_cases.json` unchanged and passing.
2. Migration: existing pump/booking/bill rows become hourly/turn; backfill of `run_seconds` from bills.
3. Confirm at per-bigha pump creates exactly one agreement + installment 1; a second booking of the same plot links to it and issues nothing; two concurrent confirms do not create two agreements.
4. Plot area edit after agreement does not change the agreement; pump `bigha_rate` edit does not change existing agreements.
5. Stop in per-bigha mode: no Bill, `run_seconds/paused_seconds` stored, `turn_recorded` sent; stop in hourly mode exactly as before.
6. Auto-stop after 60 min pause in per-bigha mode: no Bill, priority still granted.
7. `issue_season_installments`: issues on due date, idempotent on repeated runs, never before agreement creation.
8. Season bill reminder at 24 h and auto-accept at 72 h through the existing jobs.
9. R17 dispute: invalid claims rejected; adjust first / adjust last match `season_cases.json`; keep requires note; farmer can accept a kept bill.
10. Ledger and dues include season bills; FIFO paid allocation across mixed turn + season bills of the same farmer and pump.
11. Mode switch blocked with active agreement or confirmed/running/paused booking (`billing_mode_locked`); allowed otherwise.
12. SMS: `PANI NO <code> <decimals>` on season bill, `PANI STOP` reply in per-bigha mode, all new templates ≤ 2 segments in bn and en.
13. Scoping: farmer cannot see another farmer's agreement (404); owner sees only own pumps.

Frontend (vitest): `lib/billing.ts` season functions against `shared/season_cases.json`; i18n key-set equality; components render season bill and per-bigha live view without the ৳ estimate.

---

## 8. Steps (stop and report after each)

### Step 1 — Inspect and plan (no code changes)
Read `CLAUDE.md`, `docs/PROGRESS.md`, `docs/MASTER_PROMPT.md` sections 2, 4, 5, 6, 7, 9, 10 and the real code for pumps, bookings, billing, ledger, smsbot, notifications, jobs, seed, and the frontend pages listed in section 6. Run the full test suites and record the baseline counts. Report:
- a mapping table "this file says → repo has" for every model, field, service, endpoint, page and i18n key named here;
- anything in the repo that makes a rule here hard (e.g. `Bill.booking` used as non-null in many places, offline outbox assumptions) and your proposed handling;
- the exact list of files you will change in Steps 2–5.
Do not edit files. Stop.

### Step 2 — Models, migrations, engine
Section 3, section 4.1, `shared/season_cases.json`, Django admin for `SeasonAgreement` (read-mostly, list filters by pump/status) and the new fields. Tests 1, 2.
Acceptance: ☐ migrate clean on seeded DB ☐ all old tests pass ☐ season cases pass ☐ admin shows agreements.

### Step 3 — Services, API, SMS, jobs
Sections 4.2–4.4 and 5. Tests 3–13 (backend).
Acceptance: ☐ per-bigha flow works end to end with curl/HTTPie (show the calls) ☐ hourly flow unchanged ☐ new SMS visible at `/dev/sms` ☐ `run_jobs` lists the new jobs.

### Step 4 — Frontend
Section 6 and frontend tests.
Acceptance: ☐ owner switches a fresh pump to per-bigha ☐ farmer sees season preview and books ☐ owner confirms, farmer gets installment 1 ☐ turn runs with no ৳ estimate and leaves a run record ☐ farmer disputes area, owner adjusts, ledger updates ☐ Season pages show hours per bigha ☐ Bangla and English, 360 px, no overflow ☐ `npm run build` ok.

### Step 5 — Seed, demo, docs
- Seed: add a second pump for Rahim (`8801912000001`), e.g. "রহিমের পাম্প ২ (বোরো চুক্তি)", `per_bigha`, ৳1500/bigha, 2 installments, current season; Salma (`8801412000003`) with a 2-bigha plot, an agreement, installment 1 accepted and part paid, and two completed turns with pauses so the run record and hours per bigha show real numbers. Keep all existing seed data and the hourly demo unchanged.
- Demo script (`docs/DEMO.md` or wherever it lives): add a 45-second "per-bigha mode" segment: switch mode on a new pump → farmer books, sees season charge → owner confirms → installment SMS at `/dev/sms` → run a turn, show run record → `PANI NO <code> 90` → owner adjusts → ledger.
- README: one paragraph "Billing modes" and the new endpoints.
Acceptance: ☐ `seed_demo` (or the real seed command) reruns cleanly ☐ demo steps work in a fresh DB.

---

## 9. Cut list (if short on time)

Drop in this order and note it in `PROGRESS.md`:
1. Installments (fix `installments = 1`, keep the field).
2. Season pages `/o/season`, `/f/season` (keep the agreement inside BillDetail and the run record in BookingDetail).
3. SMS area dispute (keep app dispute).
4. Hours per bigha figure.
Never cut: mode per pump with migration default hourly, R14 rate/area lock, R15 amount, season bills in ledger/dues, accept/dispute in the app, no per-turn bill in per-bigha mode, run record kept in both modes, hourly mode unchanged.

---

## 10. Out of scope

Crop-share payment (১/৪ or ১/৩ of the harvest), regional bigha sizes other than 33 decimal, cancelling an agreement from the app, mixing modes inside one pump in one season, per-bigha rates that differ by plot. Mention them in the README as roadmap items.

---

## Appendix — প্রপোজাল আর প্রজেক্ট ডেসক্রিপশনে যোগ করার লাইন (Alice-এর জন্য, Claude Code-এর কাজ না)

প্রপোজালে এখন লেখা আছে বেশিরভাগ কৃষক বিঘা হিসেবে দেন, আর Risk টেবিলে "flat-fee mode is on the roadmap"। এখন ফিচারটা থাকলে এই লাইনগুলো বদলে দিন (ইংরেজিতে, কারণ প্রপোজাল ইংরেজিতে):

**১. One-line / brief description (শেষে যোগ করুন):**
> PaniPala supports both ways villages pay for water: a fixed price per bigha for the season, or fair hourly billing that charges only for minutes the pump actually ran.

**২. Executive summary, "Solution" প্যারাগ্রাফের শেষে:**
> Owners choose per pump: per-bigha season billing (land area × rate, in installments, as most villages pay today) or hourly billing. In both modes every turn is timed and logged, so a farmer who says "my field got less water" has a record.

**৩. Features টেবিল, "Register pump" সারিতে:**
> Billing mode: per hour (৳/hour) or per bigha for the season (৳/bigha, 1–3 installments)

**৪. Fair-billing rules টেবিলের নিচে নতুন সারি (R13–R17 ছোট করে):**
> R13 Mode per pump, locked per booking · R14 Area and rate locked when the first turn is accepted · R15 Amount = area × rate per bigha (33 decimal = 1 bigha) · R16 Installments enter the same ledger and Accept/Dispute flow · R17 Farmer can dispute the plot size; owner adjusts or keeps with a note.

**৫. Risk টেবিলে "Owner prefers a flat fee" সারি বদলে:**
> Supported: per-bigha season mode. The owner still gets the calendar, turn log, dues board and SMS; farmers get a time record per turn. PaniPala shows hours per bigha so owners can see when hourly pricing would be fairer.

**৬. Impact / Pilot metric (ঐচ্ছিক):**
> Because both modes log run time, the pilot can compare water hours per bigha between per-bigha and hourly pumps on real data.

**৭. ডেমো ভিডিওতে এক লাইন বলুন:** "Owners can bill per bigha for the season, the way most villages pay today, or per hour. Either way, every turn is timed and recorded."
