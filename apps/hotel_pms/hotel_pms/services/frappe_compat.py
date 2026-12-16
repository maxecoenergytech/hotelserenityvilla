from __future__ import annotations

from typing import Any

try:
    import frappe
    from frappe.model.document import Document as FrappeDocument

    HAS_FRAPPE = True
except ImportError:
    frappe = None  # type: ignore[assignment]
    HAS_FRAPPE = False

    class FrappeDocument:  # type: ignore[no-redef]
        """Lightweight Document base class for standalone unit tests without Frappe."""

        def __init__(self, *args: Any, **kwargs: Any) -> None:
            data: dict[str, Any] = {}
            if args and isinstance(args[0], dict):
                data.update(args[0])
            data.update(kwargs)
            for key, value in data.items():
                setattr(self, key, value)

        def get(self, key: str, default: Any = None) -> Any:
            return getattr(self, key, default)


def throw_validation_error(message: str) -> None:
    """Raise frappe.ValidationError inside Frappe, or ValueError in standalone Python."""
    if HAS_FRAPPE and frappe is not None:
        frappe.throw(message)
    raise ValueError(message)
