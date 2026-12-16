from __future__ import annotations

try:
    from frappe.model.document import Document
except ImportError:  # pragma: no cover

    class Document:  # type: ignore[no-redef]
        def __init__(self, **kwargs):
            for key, value in kwargs.items():
                setattr(self, key, value)


class KitchenStation(Document):
    def validate(self) -> None:
        if not getattr(self, "station_name", None):
            raise ValueError("Station Name is required.")
