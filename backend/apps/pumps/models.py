from datetime import date, time

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


def _minutes(t: time) -> int:
    return t.hour * 60 + t.minute


class Pump(models.Model):
    class PowerSource(models.TextChoices):
        ELECTRIC = "electric", "Electric"
        DIESEL = "diesel", "Diesel"

    class BillingMode(models.TextChoices):
        HOURLY = "hourly", "Per hour"
        PER_BIGHA = "per_bigha", "Per bigha (season)"

    class SlotLength(models.IntegerChoices):
        M60 = 60, "60 min"
        M90 = 90, "90 min"
        M120 = 120, "120 min"
        M180 = 180, "180 min"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="pumps", limit_choices_to={"role": "owner"}
    )
    name = models.CharField(max_length=80)
    village = models.CharField(max_length=60)
    upazila = models.CharField(max_length=60)
    district = models.CharField(max_length=60, blank=True)
    power_source = models.CharField(max_length=10, choices=PowerSource.choices)
    hourly_rate = models.PositiveIntegerField(validators=[MinValueValidator(1), MaxValueValidator(2000)])
    # R13 (docs/BIGHA_MODE.md): hourly bills each turn; per_bigha bills a season agreement per plot.
    billing_mode = models.CharField(max_length=10, choices=BillingMode.choices, default=BillingMode.HOURLY)
    bigha_rate = models.PositiveIntegerField(
        null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(20000)]
    )  # taka per bigha per season; required in per_bigha mode
    installments = models.PositiveSmallIntegerField(
        default=1, validators=[MinValueValidator(1), MaxValueValidator(3)]
    )
    slot_minutes = models.PositiveSmallIntegerField(choices=SlotLength.choices, default=SlotLength.M120)
    open_time = models.TimeField(default=time(6, 0))
    close_time = models.TimeField(default=time(18, 0))
    season_start = models.DateField()
    season_end = models.DateField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.name} ({self.village})"

    def clean(self):
        errors = {}
        if self.open_time and self.close_time:
            span = _minutes(self.close_time) - _minutes(self.open_time)
            if span <= 0:
                errors["close_time"] = "close_time must be after open_time."
            elif self.slot_minutes and span < self.slot_minutes:
                errors["close_time"] = "Opening hours must fit at least one slot."
        if self.season_start and self.season_end and self.season_end < self.season_start:
            errors["season_end"] = "season_end must not be before season_start."
        if self.billing_mode == self.BillingMode.PER_BIGHA and not self.bigha_rate:
            errors["bigha_rate"] = "bigha_rate is required in per_bigha mode."
        if errors:
            raise ValidationError(errors)

    @property
    def slot_count(self) -> int:
        span = _minutes(self.close_time) - _minutes(self.open_time)
        return max(0, span // self.slot_minutes) if self.slot_minutes else 0

    def slot_times(self, slot_no: int) -> tuple[time, time]:
        """Local start/end time of slot `slot_no` (1-based). Slots are computed, never stored."""
        if not 1 <= slot_no <= self.slot_count:
            raise ValueError(f"slot_no {slot_no} out of range 1..{self.slot_count}")
        start = _minutes(self.open_time) + (slot_no - 1) * self.slot_minutes
        end = start + self.slot_minutes
        return time(start // 60, start % 60), time(end // 60, end % 60)

    def in_season(self, d: date) -> bool:
        return self.season_start <= d <= self.season_end


class Plot(models.Model):
    BIGHA_DECIMAL = 33  # 1 bigha = 33 decimal

    farmer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="plots", limit_choices_to={"role": "farmer"}
    )
    pump = models.ForeignKey(Pump, null=True, blank=True, on_delete=models.SET_NULL, related_name="plots")
    name = models.CharField(max_length=60)
    area_decimal = models.PositiveIntegerField()
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.name} ({self.area_decimal} dec)"

    @property
    def number(self) -> int:
        """1-based index among the farmer's plots ordered by id (used in SMS)."""
        return Plot.objects.filter(farmer_id=self.farmer_id, id__lte=self.id).count()
