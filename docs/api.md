# PaniPala API contract

> Copied from docs/MASTER_PROMPT.md section 7 (Phase 0). Keep in sync when endpoints change.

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

## Per-bigha (season) mode — additions (docs/BIGHA_MODE.md)

Only keys were added; every existing key keeps its meaning.

```
Pump      + billing_mode ("hourly" | "per_bigha"), bigha_rate (null | 1..20000), installments (1..3),
            billing_mode_locked (bool, read-only)
Booking   + billing_mode, agreement_id, run_seconds, paused_seconds,
            season_preview: {area_decimal, bigha_rate, total_taka, installments, has_agreement} | null
            (requested/confirmed bookings at per_bigha pumps only)
Live      + billing_mode; estimated_amount_taka is null in per_bigha mode
Bill      + kind ("turn" | "season"), agreement_id, installment_no, installment_count, area_decimal,
            claimed_area_decimal, due_date, season_total_taka
            (season bills: booking_id, booking_code, slot_no null; date = issue date; events [])
Agreement {id, pump: {id, name}, farmer: UserMini, plot: {id, name}, season_start, season_end, area_decimal,
           original_area_decimal, bigha_rate, installments, total_taka, original_total_taka, billed_taka,
           paid_taka, status ("active" | "closed"), created_at, turns_count, run_seconds_total, hours_per_bigha}
LedgerEntry (bill) + kind, installment_no, installment_count
```

| Method & path | Role | Body / query | Response |
|---|---|---|---|
| PATCH `pumps/{id}` | O | + `billing_mode`, `bigha_rate`, `installments` | `Pump`; 409 `billing_mode_locked`; per_bigha without `bigha_rate` → `{"bigha_rate": ["required"]}` |
| GET `agreements` | F (own), O (own pumps) | `?pump=&farmer=&status=` | `{"results": Agreement[]}` |
| GET `agreements/{id}` | F, O | | `Agreement` + `bills: Bill[]` (installments) + `turns: [{booking_id, code, date, slot_no, run_seconds, paused_seconds}]`; 404 outside scope |
| POST `bills/{id}/dispute` | F | season bill: `{claimed_area_decimal, reason}` (turn bills unchanged) | `Bill`; 400 `invalid_claim` unless 1 ≤ claimed < agreement area |
| POST `bookings/{id}/confirm` | O | | at a per_bigha pump creates or links the season agreement (and issues installment 1); 409 `plot_area_missing` / `bigha_rate_missing` |

Offline `bill_dispute` takes `claimed_area_decimal` for season bills. Season notifications carry `params.mode = "season"` plus `area, rate, total, k, n, amount, due_date, agreement_id`; new kind `turn_recorded` (`minutes, paused`).

## Implementation notes (kept in sync by phase)

- All paths are served with a trailing slash (`/api/health/`, `/api/dev/sms/`). The three Applink webhooks also accept the path without the slash, so a POST is never redirected.
- `GET dev/sms` (Phase 2) returns `{"results": SmsMessage[]}` where
  `SmsMessage {id, direction, phone, body, status, delivery_status, kind, mode, error, retries, user_name, created_at}`.
  `?phone=` accepts a full number in any format or a partial digit string.
- `dev/*` routes always exist but return 404 `not_found` unless `DEV_TOOLS_ENABLED=1` (checked per request).
- Webhook rejections (bad token, IP not allowed, wrong `applicationId` in live mode) return 403 with the standard error shape; bad JSON returns 400.
- Auth (Phase 3): `request_id` is an opaque signed string. `auth/otp/verify` errors: `otp_invalid` (wrong/used/unknown code), `otp_expired`, `otp_too_many_attempts` (6th try), `applink_unavailable` (503), `account_disabled` (403). `auth/otp/request` may also return `otp_request_failed` (400) or `applink_unavailable` (503). `auth/register` returns 201; a bad or expired (15 min) signup token returns `signup_token_invalid`. `auth/refresh` returns 401 `token_not_valid` for a bad token or an inactive user. `auth/admin-login` returns 401 `invalid_credentials` for every failure.
- Pumps/plots (Phase 4): serializer field errors come back as codes, e.g. `{"error": {"code": "validation_error", "fields": {"hourly_rate": ["max_value"], "close_time": ["too_short_for_slot"]}}}`. Pump-specific codes: `close_time: after_open | too_short_for_slot`, `season_end: before_start`. `open_time`/`close_time` accept `HH:MM` (or `HH:MM:SS`) and are returned as `HH:MM`; they default to 06:00/18:00 and `slot_minutes` to 120. `GET pumps/{id}/slots` defaults `date` to today (Dhaka); invalid date → `{"date": ["invalid"]}`. Admins get 403 on slots. `plots` uses `pump_id` (active pumps only, nullable). `DELETE plots/{id}` returns 204, or 409 `plot_in_use` when the plot has any booking. Unsetting `is_default` on the current default plot is ignored (exactly one default; deleting it moves the default to the lowest remaining id).
- Bookings (Phase 5): `POST bookings` returns 201 with `Booking`. Input errors: `pump_id`/`plot_id` → `does_not_exist` (inactive pump or another farmer's plot), `date` → `out_of_window | out_of_season`, `slot_no` → `invalid | past`. Rule errors: `slot_taken` (409), `plan_inactive` (403), `too_late_to_cancel` (409), `invalid_transition` (409), `remove` without reason → `{"reason": ["required"]}`. `GET bookings?status=` accepts a comma list; with `status=requested` results are ordered priority first. `GET notifications` returns the latest 50, newest first; `params` always include `booking_id, booking_code, pump, farmer, date (YYYY-MM-DD), slot, start, end (HH:MM)`, plus `rate` (confirmed), `reason` (removed), `is_priority` (requested).
- Turns (Phase 6): `POST bookings/{id}/events` body `{type, reason?, note?, device_time?, client_uuid?}` returns `Live` + `duplicate`. `Live.status` is the engine state `not_started | running | paused | stopped` (the booking status stays on `Booking`). Errors: `pump_busy`, `too_early_to_start`, `out_of_order`, `plan_inactive`, `invalid_transition` (409/403), `{"reason": ["required"|"invalid"]}` for pause, `{"type": ["invalid_choice"]}`. `POST bookings/{id}/no-show` → `Booking` or 409 `too_early_for_no_show`. `GET pumps/{id}/day` is owner-only. `Bill.is_paid` is always `false` until the ledger (Phase 7); `auto_accept_at` = `issued_at + 72 h` while pending, else `null`. Bill notification params: `bill_id, code, booking_id, booking_code, pump, farmer, date, minutes, rate, amount, paused`.
- Money loop (Phase 7): `bills/{id}/accept` (from `pending` or `kept`), `dispute` (`pending` only; `claimed_minutes` must be `0 <= claimed < billed_minutes` → else `must_be_less`/`min_value`; `reason` required), `resolve` (`disputed` only; `keep` needs `note`). Wrong state → 409 `invalid_transition`. `POST payments` (owner) returns 201, or 200 for a repeated `client_uuid`; `farmer_id` must be a farmer who booked the pump. Farmers can claim only at pumps they booked. `GET pumps/{id}/farmers` → `{"results": UserMini[]}` (owner only, routed in billing). `GET ledger` → `{rows, entries?}`; entries are `{type: "bill"|"payment", id, code?, date, pump, amount_taka, status, is_paid?, billed_minutes?, method?}`, newest first. `GET dues` → `{"results": LedgerRow[]}` sorted by `oldest_unpaid_date` (nulls last). `POST dues/remind` → 429 `rate_limited` (`retry_after`) within 24 h, 400 `nothing_due` when balance ≤ 0.
- Dashboards/admin (Phase 8): `dashboard/farmer` `next_booking` = the running/paused turn if any, else the earliest upcoming one that has not ended; `live` only when that booking is today and confirmed/running/paused. `dashboard/owner` `today` = all of today's bookings (any status) by start time; `running` = `Live` of the running/paused turn; `dues_total_taka` = sum of positive balances. Admin lists are paged (`?page=`, 50 per page, `{results, count, next, previous}`); `admin/users` supports `?role=&q=` (name or phone), `admin/sms` supports `?phone=` (any format or part). `PATCH admin/users/{id}` needs a boolean `is_active`; deactivating yourself → 409 `cannot_deactivate_self`. `admin/stats.applink_base_size` is `null` until Phase 10.
- Owner Plan (Phase 10): `GET subscription`, `POST subscription/subscribe | unsubscribe | refresh` (owner only) return `Subscription`. Subscribing when already `REGISTERED` (or unsubscribing when `UNREGISTERED`) is a no-op without an Applink call. In mock mode with `MOCK_SUBSCRIPTION_AUTO_CONFIRM=1` the response is already `REGISTERED` (callback applied); otherwise `PENDING` until `subscription/notify`. Errors: 503 `applink_unavailable`, 400 `subscription_failed` (Applink refused). Every status change is audited and sends an in-app `plan_status` notification (`params: {status}`). `admin/stats.applink_base_size` = Applink `query-base` (mock: count of REGISTERED; `null` if Applink is unreachable).
- Offline sync (Phase 11): `POST sync` body `{"actions": [{client_uuid, kind, payload, device_time}]}` (max 100) → `{"results": [{client_uuid, ok, error_code?, data?}]}` in the same order. Kinds and payloads: `turn_event` `{booking_id, type, reason?, note?}` (owner; `data` = `Live` + `duplicate`), `bill_accept` `{bill_id}` and `bill_dispute` `{bill_id, claimed_minutes, reason}` (farmer; `data` = `Bill`), `payment_record` `{pump_id, farmer_id, amount_taka, method, bkash_trx_id?, note?}` (owner; `data` = `Payment`). Each action runs in its own transaction with `source = "offline_sync"`; one failure never blocks the others. Error codes per action: any `DomainError` code, `not_found`, `forbidden`, `validation_error`. Repeats are no-ops (TurnEvent/Payment `client_uuid`; accept/dispute check the current bill state).
