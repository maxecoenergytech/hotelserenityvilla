from __future__ import annotations

try:
    from frappe.model.document import Document
except ImportError:  # pragma: no cover

    class Document:  # type: ignore[no-redef]
        def __init__(self, **kwargs):
            for key, value in kwargs.items():
                setattr(self, key, value)


VALID_KOT_STATUSES = ("New", "Preparing", "Ready", "Served", "Void")


class KOT(Document):
    def validate(self) -> None:
        if not getattr(self, "table_order", None):
            raise ValueError("Table Order is required for KOT.")
        if not getattr(self, "kitchen_station", None):
            raise ValueError("Kitchen Station is required for KOT.")
        status = getattr(self, "status", "New")
        if status not in VALID_KOT_STATUSES:
            raise ValueError(f"Invalid KOT status: {status}")
