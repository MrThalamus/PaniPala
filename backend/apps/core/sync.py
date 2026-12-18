"""Offline outbox sync: POST /api/sync (MASTER_PROMPT 10.5, Phase 11).

Actions are processed in array order, each in its own transaction, through the same services as the
normal endpoints with source="offline_sync". Each action is idempotent by its client_uuid:
- turn_event:     TurnEvent.client_uuid (repeat → current Live, duplicate)
- payment_record: Payment.client_uuid
- bill_accept / bill_dispute: a repeat finds the bill already accepted / disputed with the same minutes
One failing action never blocks the others.
"""

from __future__ import annotations

import uuid

from django.db import transaction
from django.http import Http404
from django.utils.dateparse import parse_datetime
from rest_framework.exceptions import APIException

from .exceptions import DomainError, validation_error

SOURCE = "offline_sync"
KINDS = ("turn_event", "bill_accept", "bill_dispute", "payment_record")
MAX_ACTIONS = 100


def _uuid(raw) -> uuid.UUID:
    try:
        return uuid.UUID(str(raw))
    except (TypeError, ValueError):
        raise validation_error({"client_uuid": ["invalid"]}) from None


def _device_time(raw):
    if not raw:
        return None
    dt = parse_datetime(str(raw))
    if dt is None or dt.tzinfo is None:
        raise validation_error({"device_time": ["invalid"]})
    return dt


def _int(payload: dict, key: str) -> int:
    value = payload.get(key)
    if isinstance(value, bool) or not isinstance(value, int):
        if isinstance(value, str) and value.isdigit():
            return int(value)
        raise validation_error({key: ["invalid"]})
    return value


def _require_role(user, role: str) -> None:
    if user.role != role:
        raise DomainError("forbidden", "This action is not allowed for your account.", status=403)


def _turn_event(user, cu, payload, device_time):
    from apps.bookings import services
    from apps.bookings.live import live_for
    from apps.bookings.views import get_booking

    _require_role(user, "owner")
    b = get_booking(user, _int(payload, "booking_id"))
    b, duplicate = services.turn_event(b, user, str(payload.get("type", "")), reason=str(payload.get("reason") or ""),
                                       note=str(payload.get("note") or ""), device_time=device_time, client_uuid=cu,
                                       source=SOURCE)
    return {**live_for(get_booking(user, b.pk)), "duplicate": duplicate}


def _bill_accept(user, cu, payload, device_time):
    from apps.billing import services
    from apps.billing.serializers import BillSerializer
    from apps.billing.views import get_bill

    _require_role(user, "farmer")
    bill = get_bill(user, _int(payload, "bill_id"))
    if bill.status != "accepted":  # a repeated sync of the same accept is a no-op
        services.accept_bill(bill, user, source=SOURCE)
    return BillSerializer(get_bill(user, bill.pk)).data


def _bill_dispute(user, cu, payload, device_time):
    from apps.billing import services
    from apps.billing.serializers import BillSerializer
    from apps.billing.views import get_bill

    _require_role(user, "farmer")
    bill = get_bill(user, _int(payload, "bill_id"))
    if bill.kind == "season":  # R17: same action, the claim is a plot area
        area = _int(payload, "claimed_area_decimal")
        if not (bill.status == "disputed" and bill.claimed_area_decimal == area):  # repeat → no-op
            services.dispute_bill(bill, user, None, str(payload.get("reason") or ""), source=SOURCE,
                                  claimed_area_decimal=area)
        return BillSerializer(get_bill(user, bill.pk)).data
    minutes = _int(payload, "claimed_minutes")
    if not (bill.status == "disputed" and bill.claimed_minutes == minutes):  # repeat → no-op
        services.dispute_bill(bill, user, minutes, str(payload.get("reason") or ""), source=SOURCE)
    return BillSerializer(get_bill(user, bill.pk)).data


def _payment_record(user, cu, payload, device_time):
    from apps.billing import services
    from apps.billing.serializers import PaymentSerializer
    from apps.billing.views import farmers_of_pump
    from apps.pumps.models import Pump

    _require_role(user, "owner")
    pump = Pump.objects.filter(pk=_int(payload, "pump_id"), owner=user).first()
    if pump is None:
        raise validation_error({"pump_id": ["does_not_exist"]})
    farmer_id = _int(payload, "farmer_id")
    farmer = next((f for f in farmers_of_pump(pump) if f.pk == farmer_id), None)
    if farmer is None:
        raise validation_error({"farmer_id": ["does_not_exist"]})
    amount = _int(payload, "amount_taka")
    method = str(payload.get("method", ""))
    if amount < 1:
        raise validation_error({"amount_taka": ["min_value"]})
    if method not in ("cash", "bkash"):
        raise validation_error({"method": ["invalid_choice"]})
    payment, _ = services.record_payment(user, pump, farmer, amount, method, str(payload.get("bkash_trx_id") or ""),
                                         str(payload.get("note") or ""), client_uuid=cu, source=SOURCE)
    return PaymentSerializer(payment).data


HANDLERS = {
    "turn_event": _turn_event,
    "bill_accept": _bill_accept,
    "bill_dispute": _bill_dispute,
    "payment_record": _payment_record,
}


def process(user, actions) -> list[dict]:
    if not isinstance(actions, list):
        raise validation_error({"actions": ["invalid"]})
    if len(actions) > MAX_ACTIONS:
        raise validation_error({"actions": ["too_many"]})
    results = []
    for action in actions:
        action = action if isinstance(action, dict) else {}
        raw_uuid = action.get("client_uuid")
        result = {"client_uuid": raw_uuid, "ok": False}
        try:
            cu = _uuid(raw_uuid)
            kind = action.get("kind")
            if kind not in HANDLERS:
                raise validation_error({"kind": ["invalid_choice"]})
            payload = action.get("payload") if isinstance(action.get("payload"), dict) else {}
            with transaction.atomic():
                data = HANDLERS[kind](user, cu, payload, _device_time(action.get("device_time")))
            result.update(ok=True, data=data)
        except DomainError as err:
            result["error_code"] = err.code
        except Http404:
            result["error_code"] = "not_found"
        except APIException as err:
            result["error_code"] = getattr(err, "default_code", "error")
        results.append(result)
    return results
