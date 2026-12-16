from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

try:
    from frappe.model.document import Document
except ImportError:  # pragma: no cover

    class Document:  # type: ignore[no-redef]
        def __init__(self, **kwargs):
            for key, value in kwargs.items():
                setattr(self, key, value)


VALID_ORDER_TYPES = ("Dine-in", "Takeaway", "Room")
VALID_ORDER_STATUSES = ("Draft", "Placed", "Preparing", "Ready", "Served", "Paid", "Void")
VALID_HOTEL_SYNC_STATUSES = ("Not Applicable", "Pending", "Synced", "Failed", "Voided")


class TableOrder(Document):
    def validate(self) -> None:
        order_type = getattr(self, "order_type", "Dine-in")
        if order_type not in VALID_ORDER_TYPES:
            raise ValueError(f"Invalid order type: {order_type}")

        if order_type == "Dine-in" and not getattr(self, "table", None):
            raise ValueError("Table is required for Dine-in orders.")

        if order_type == "Room":
            if not getattr(self, "room_number", None):
                raise ValueError("Room Number is required for Room orders.")
            if getattr(self, "hotel_sync_status", "Not Applicable") == "Not Applicable":
                self.hotel_sync_status = "Pending"
            if not getattr(self, "idempotency_key", None) and getattr(self, "name", None):
                self.idempotency_key = f"POS-{self.name}"
        else:
            if not getattr(self, "hotel_sync_status", None):
                self.hotel_sync_status = "Not Applicable"

        status = getattr(self, "status", "Draft")
        if status not in VALID_ORDER_STATUSES:
            raise ValueError(f"Invalid order status: {status}")

        self.calculate_totals()

    def calculate_totals(self, tax_rate: Decimal | str | float = Decimal("5.0")) -> None:
        items = getattr(self, "items", None) or []
        net = Decimal("0.00")
        for item in items:
            if getattr(item, "kitchen_status", "New") == "Void":
                continue
            qty = Decimal(str(getattr(item, "qty", 0)))
            rate = Decimal(str(getattr(item, "rate", 0)))
            line_amount = (qty * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
            item.amount = float(line_amount)
            net += line_amount

        rate_dec = Decimal(str(tax_rate))
        tax = (net * rate_dec / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        grand = (net + tax).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

        self.net_total = float(net)
        self.tax_total = float(tax)
        self.grand_total = float(grand)
