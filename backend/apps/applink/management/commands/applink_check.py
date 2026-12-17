"""Phase 15 live check: call the real Applink API once per feature and print exactly what it answered.

Always uses the live adapter, whatever APPLINK_MODE says, so the hosted demo can stay in mock mode while
the real credentials are tested. Every call is also saved as an ApplinkCallLog row (password masked).

    # 1) OTP request + one SMS + subscription charging info + base size
    python manage.py applink_check --phone 019XXXXXXXX
    # 2) after the OTP arrives on the phone: verify it with the referenceNo printed by step 1
    python manage.py applink_check --phone 019XXXXXXXX --reference <referenceNo> --otp <code>
"""

from __future__ import annotations

import json

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.core.exceptions import DomainError
from apps.core.phone import is_banglalink, normalize_phone, to_applink

from ...base import ApplinkError, ApplinkUnavailable
from ...live import LiveApplinkClient
from ...models import ApplinkCallLog

ENGLISH_TEXT = "PaniPala: test message from applink_check."
BANGLA_TEXT = "পানি পালা: পরীক্ষামূলক বার্তা। PaniPala test."


class Command(BaseCommand):
    help = "Call the real Applink API (OTP, SMS, Subscription) once and print the answers. Never prints the password."

    def add_arguments(self, parser):
        parser.add_argument("--phone", required=True, help="Test number, e.g. 019XXXXXXXX or 88019XXXXXXXX")
        parser.add_argument("--reference", help="referenceNo from an earlier OTP request (use with --otp)")
        parser.add_argument("--otp", help="Code received on the phone; verifies it instead of requesting a new one")
        parser.add_argument("--bangla", action="store_true", help="Send the test SMS in Bangla (Unicode check)")
        parser.add_argument("--no-sms", action="store_true", help="Skip the SMS send")

    def handle(self, *args, **opts):
        if not settings.APPLINK_APP_ID or not settings.APPLINK_PASSWORD:
            raise CommandError("APPLINK_APP_ID and APPLINK_PASSWORD must be set in backend/.env")
        if bool(opts["otp"]) != bool(opts["reference"]):
            raise CommandError("--otp and --reference go together (the referenceNo comes from the OTP request run)")
        try:
            phone = normalize_phone(opts["phone"])
        except DomainError as exc:
            raise CommandError(f"--phone: {exc.message}") from exc

        self._secrets = [s for s in (settings.APPLINK_PASSWORD, settings.APPLINK_OTP_PASSWORD) if s]
        client = LiveApplinkClient()
        first_log_id = ApplinkCallLog.objects.order_by("-id").values_list("id", flat=True).first() or 0

        self._header("Settings")
        self._line(f"APPLINK_MODE (site)      {settings.APPLINK_MODE}  (this command always calls live)")
        self._line(f"Base URL                 {settings.APPLINK_BASE_URL}")
        self._line(f"App ID                   {settings.APPLINK_APP_ID}")
        otp_app = settings.APPLINK_OTP_APP_ID or settings.APPLINK_APP_ID
        self._line(f"OTP app ID               {otp_app}{'' if otp_app != settings.APPLINK_APP_ID else ' (same app)'}")
        self._line(f"SMS source address       {settings.APPLINK_SMS_SOURCE_ADDRESS or '(empty: not sent)'}")
        self._line(f"Phone sent as            {to_applink(phone)}  (APPLINK_TEL_PLUS={int(bool(settings.APPLINK_TEL_PLUS))})")
        if not is_banglalink(phone):
            self._line(self.style.WARNING("Warning: not a Banglalink number (019/014); Applink may refuse it."))

        failures = 0
        if opts["otp"]:
            failures += self._step("OTP verify", lambda: client.otp_verify(opts["reference"], opts["otp"]))
        else:
            failures += self._step("OTP request", lambda: client.otp_request(phone))
            if not opts["no_sms"]:
                text = BANGLA_TEXT if opts["bangla"] else ENGLISH_TEXT
                failures += self._step("SMS send", lambda: client.sms_send([phone], text))
            failures += self._step("Subscription charging info", lambda: client.subscription_charging_info([phone]))
            failures += self._step("Subscription base size", lambda: {"base_size": client.subscription_base_size()})

        self._header("ApplinkCallLog rows from this run (password shown as ***)")
        for log in ApplinkCallLog.objects.filter(id__gt=first_log_id).order_by("id"):
            self._line(f"#{log.id} {log.endpoint}  http={log.http_status}  statusCode={log.status_code or '-'}  "
                       f"{log.duration_ms} ms{'  error=' + log.error if log.error else ''}")
            self._line("  request:  " + self._json(log.request_json))
            self._line("  response: " + self._json(log.response_json))

        if failures:
            raise CommandError(f"{failures} step(s) failed; see above.")
        self._line(self.style.SUCCESS("\nAll steps answered S1000."))

    # --- output helpers -------------------------------------------------------------------------

    def _step(self, name: str, call) -> int:
        """Run one Applink call; print its parsed result. Returns 1 on failure, 0 on success."""
        self._header(name)
        try:
            result = call()
        except ApplinkError as exc:
            self._line(self.style.ERROR(f"FAILED  statusCode={exc.code}  statusDetail={exc.detail}"))
            return 1
        except ApplinkUnavailable as exc:
            self._line(self.style.ERROR(f"FAILED  no usable answer: {exc}"))
            return 1
        if isinstance(result, dict):
            result = {k: v for k, v in result.items() if k != "raw"}  # raw answer is printed with the call log
        self._line(self.style.SUCCESS("OK  ") + self._json(result))
        return 0

    def _json(self, obj) -> str:
        return self._scrub(json.dumps(obj, ensure_ascii=False))

    def _scrub(self, text: str) -> str:
        for secret in self._secrets:
            text = text.replace(secret, "***")
        return text

    def _header(self, title: str):
        self.stdout.write("\n" + self.style.MIGRATE_HEADING(f"== {title} =="))

    def _line(self, text: str):
        self.stdout.write(self._scrub(text))
