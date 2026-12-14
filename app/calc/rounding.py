"""Money rounding helpers (Decimal, ROUND_HALF_UP to cents)."""

from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def money(x: Decimal) -> Decimal:
    """Round to cents, half up."""
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def monthly_rate(annual_rate_pct: Decimal) -> Decimal:
    """Convert an annual percentage rate to a monthly fraction (unrounded)."""
    return Decimal(annual_rate_pct) / 1200
