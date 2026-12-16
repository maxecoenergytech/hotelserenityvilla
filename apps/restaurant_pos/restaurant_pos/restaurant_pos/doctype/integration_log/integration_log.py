from __future__ import annotations

try:
    from frappe.model.document import Document
except ImportError:  # pragma: no cover

    class Document:  # type: ignore[no-redef]
        def __init__(self, **kwargs):
            for key, value in kwargs.items():
                setattr(self, key, value)


VALID_LOG_STATUSES = ("Pending", "Success", "Retrying", "Failed")


class IntegrationLog(Document):
    def validate(self) -> None:
        if not getattr(self, "event_id", None):
            raise ValueError("Event ID is required.")
        status = getattr(self, "status", "Pending")
        if status not in VALID_LOG_STATUSES:
            raise ValueError(f"Invalid integration log status: {status}")
