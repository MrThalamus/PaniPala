# Applink integration

> Copied from docs/MASTER_PROMPT.md section 8 (Phase 0). Add real findings under "Findings" below (Phase 15).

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
`TODO(applink)`: real values for `applicationHash` and `applicationMetaData` for a web PWA (use `client: "WEBAPP"`, `device: "browser"`, `os: "web"`, `appCode: FRONTEND_URL` until confirmed). OTP length: 5 digits (seen in live mode, Dec 2026).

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

- `otp_request`: reference `MOCK-<uuid>`, writes an outgoing `SmsMessage` "PaniPala OTP: 12345" to the inbox. Returns S1000.
- `otp_verify`: code `"12345"` → S1000 with `subscription_status: "INITIAL"`; anything else → E1850. (Expiry is enforced by our own `OtpRequest.expires_at` in both modes.)
- `sms_send`: saves `SmsMessage(direction=out, status=sent, mode=mock, applink_message_id=MOCK-…, delivery_status=DELIVERED)`.
- `subscription_send(subscribe=True)`: returns `PENDING`; if `MOCK_SUBSCRIPTION_AUTO_CONFIRM=1`, immediately calls the same notify handler with `REGISTERED` (so the demo shows the callback in `ApplinkCallLog`). `subscribe=False` → handler with `UNREGISTERED`.
- `subscription_charging_info`: returns current DB status, `last_charged_amount: "50"`, today's date.
- `subscription_base_size`: count of REGISTERED subscriptions.

**Risk to keep visible (docs/applink.md + README):** Applink's OTP page says a successful OTP verify activates the app's subscription. If true, farmers logging in could be charged. Mitigation built in: `APPLINK_OTP_APP_ID/PASSWORD` can point to a separate free Applink app used only for login, while the Owner Plan uses `APPLINK_APP_ID`. We store `OtpRequest.applink_subscription_status` to detect it. Confirm with Applink before go-live.

### 8.6 Live mode (`live.py`)

`requests.post(APPLINK_BASE_URL + path, json=body, timeout=APPLINK_TIMEOUT_SECONDS)`. HTTP error / timeout → `ApplinkUnavailable` (API returns 503 `applink_unavailable`). Non-`S1000` → `ApplinkError(code, detail)`. No automatic retry except SMS via the jobs runner. Every unknown field handling has a `# TODO(applink)` comment.


## Findings

_None yet: running in mock mode._
