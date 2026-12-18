"""docs/BIGHA_MODE.md 3.5: copy run_seconds / paused_seconds from each existing turn bill onto its booking,
so every completed turn has a run record. Existing pumps, bookings and bills are already hourly / turn
through the field defaults."""

from django.db import migrations


def backfill(apps, schema_editor):
    Booking = apps.get_model("bookings", "Booking")
    Bill = apps.get_model("billing", "Bill")
    for bill in Bill.objects.filter(booking__isnull=False).only("booking_id", "run_seconds", "paused_seconds"):
        Booking.objects.filter(pk=bill.booking_id, run_seconds__isnull=True).update(
            run_seconds=bill.run_seconds, paused_seconds=bill.paused_seconds)


class Migration(migrations.Migration):

    dependencies = [
        ("bookings", "0002_bigha_mode"),
        ("billing", "0002_bigha_mode"),
    ]

    operations = [
        migrations.RunPython(backfill, reverse_code=migrations.RunPython.noop),
    ]
