from __future__ import annotations

try:
    from frappe.model.document import Document
except ImportError:  # pragma: no cover

    class Document:  # type: ignore[no-redef]
        def __init__(self, **kwargs):
            for key, value in kwargs.items():
                setattr(self, key, value)


VALID_TABLE_STATUSES = ("Available", "Occupied", "Reserved", "Out of Service")


class RestaurantTable(Document):
    def validate(self) -> None:
        if not getattr(self, "table_number", None):
            raise ValueError("Table Number is required.")
        capacity = getattr(self, "capacity", 1)
        if capacity is not None and int(capacity) < 1:
            raise ValueError("Table capacity must be at least 1.")
        status = getattr(self, "status", "Available")
        if status not in VALID_TABLE_STATUSES:
            raise ValueError(f"Invalid table status: {status}")
