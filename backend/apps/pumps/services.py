"""Pump and plot write services (transaction + AuditLog)."""

from django.db import transaction
from django.forms.models import model_to_dict

from apps.core.audit import audit
from apps.core.exceptions import DomainError

from .models import Plot, Pump

PUMP_FIELDS = ["name", "village", "upazila", "district", "power_source", "hourly_rate", "billing_mode", "bigha_rate",
               "installments", "slot_minutes", "open_time", "close_time", "season_start", "season_end", "is_active"]
PLOT_FIELDS = ["name", "area_decimal", "pump", "is_default"]


def _snap(obj, fields) -> dict:
    return model_to_dict(obj, fields=fields)


def create_pump(owner, data: dict) -> Pump:
    with transaction.atomic():
        pump = Pump.objects.create(owner=owner, **data)
        audit(owner, "pump.create", pump, {}, _snap(pump, PUMP_FIELDS))
    return pump


def update_pump(pump: Pump, actor, data: dict) -> Pump:
    """Rate changes only change Pump.hourly_rate / bigha_rate; bookings lock the rate on confirm (R3) and season
    agreements lock theirs (R14). The billing mode can change only while billing_mode_locked is false (R13)."""
    from apps.billing.season import billing_mode_locked

    with transaction.atomic():
        pump = Pump.objects.select_for_update().get(pk=pump.pk)
        if "billing_mode" in data and data["billing_mode"] != pump.billing_mode and billing_mode_locked(pump):
            raise DomainError("billing_mode_locked", "The billing mode cannot change while this pump has a season "
                                                     "agreement or a confirmed or running turn.", status=409)
        before = _snap(pump, PUMP_FIELDS)
        for key, value in data.items():
            setattr(pump, key, value)
        pump.save()
        audit(actor, "pump.update", pump, before, _snap(pump, PUMP_FIELDS))
    return pump


def create_plot(farmer, data: dict) -> Plot:
    with transaction.atomic():
        make_default = bool(data.pop("is_default", False)) or not Plot.objects.filter(farmer=farmer).exists()
        if make_default:
            Plot.objects.filter(farmer=farmer, is_default=True).update(is_default=False)
        plot = Plot.objects.create(farmer=farmer, is_default=make_default, **data)
        audit(farmer, "plot.create", plot, {}, _snap(plot, PLOT_FIELDS))
    return plot


def update_plot(plot: Plot, actor, data: dict) -> Plot:
    """Exactly one default plot per farmer: setting a default unsets the old one; the current
    default cannot be unset directly (choose another plot as default instead)."""
    with transaction.atomic():
        before = _snap(plot, PLOT_FIELDS)
        make_default = data.pop("is_default", None)
        for key, value in data.items():
            setattr(plot, key, value)
        if make_default:
            Plot.objects.filter(farmer_id=plot.farmer_id, is_default=True).exclude(pk=plot.pk).update(is_default=False)
            plot.is_default = True
        plot.save()
        audit(actor, "plot.update", plot, before, _snap(plot, PLOT_FIELDS))
    return plot


def delete_plot(plot: Plot, actor) -> None:
    """Plots with bookings are kept (bookings and bills point to them): 409 plot_in_use."""
    with transaction.atomic():
        if plot.bookings.exists():
            raise DomainError("plot_in_use", "This plot has bookings and cannot be deleted.", status=409)
        was_default, farmer_id = plot.is_default, plot.farmer_id
        audit(actor, "plot.delete", plot, _snap(plot, PLOT_FIELDS), {})
        plot.delete()
        if was_default:
            nxt = Plot.objects.filter(farmer_id=farmer_id).order_by("id").first()
            if nxt is not None:
                nxt.is_default = True
                nxt.save(update_fields=["is_default"])
