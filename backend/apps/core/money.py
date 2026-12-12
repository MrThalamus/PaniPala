"""Money helpers. All money is integer taka (no floats, no Decimal). Pure module."""


def amount_for(minutes: int, rate: int) -> int:
    """R2: taka for `minutes` at `rate` taka/hour, integer half-up. 90 min x 100 = 150."""
    return (minutes * rate + 30) // 60
