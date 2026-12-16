from __future__ import annotations

from decimal import Decimal

try:
    from frappe.model.document import Document
except ImportError:  # pragma: no cover

    class Document:  # type: ignore[no-redef]
        def __init__(self, **kwargs):
            for key, value in kwargs.items():
                setattr(self, key, value)


class RestaurantOutlet(Document):
    def validate(self) -> None:
        if not getattr(self, "outlet_name", None):
            raise ValueError("Outlet Name is required.")
        tax_rate = getattr(self, "tax_rate", 0)
        if tax_rate is not None and Decimal(str(tax_rate)) < Decimal("0"):
            raise ValueError("Tax rate cannot be negative.")
