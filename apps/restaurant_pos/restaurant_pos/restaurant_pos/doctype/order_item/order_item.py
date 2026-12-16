from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

try:
    from frappe.model.document import Document
except ImportError:  # pragma: no cover

    class Document:  # type: ignore[no-redef]
        def __init__(self, **kwargs):
            for key, value in kwargs.items():
                setattr(self, key, value)


VALID_KITCHEN_STATUSES = ("New", "Preparing", "Ready", "Served", "Void")


class OrderItem(Document):
    def validate(self) -> None:
        qty = Decimal(str(getattr(self, "qty", 0)))
        rate = Decimal(str(getattr(self, "rate", 0)))
        if qty <= Decimal("0"):
            raise ValueError("Order item quantity must be greater than zero.")
        if rate < Decimal("0"):
            raise ValueError("Order item rate cannot be negative.")
        self.amount = float((qty * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
        status = getattr(self, "kitchen_status", "New")
        if status not in VALID_KITCHEN_STATUSES:
            raise ValueError(f"Invalid kitchen status: {status}")
