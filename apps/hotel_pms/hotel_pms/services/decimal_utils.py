from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

MONEY_QUANTIZER = Decimal("0.01")
ZERO = Decimal("0.00")


def to_decimal(value: Decimal | int | float | str | None) -> Decimal:
    """Convert numeric or string values to Decimal without binary float drift."""
    if value is None or value == "":
        return ZERO
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def quantize_money(value: Decimal | int | float | str | None) -> Decimal:
    """Round a monetary value to 2 decimal places using ROUND_HALF_UP."""
    return to_decimal(value).quantize(MONEY_QUANTIZER, rounding=ROUND_HALF_UP)
