from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal
from typing import Any

try:
    from frappe.model.document import Document  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - standalone test environment

    class Document:  # type: ignore[no-redef]
        """Minimal fallback Document base when frappe is not installed."""

        def __init__(self, **kwargs: Any) -> None:
            for key, value in kwargs.items():
                setattr(self, key, value)


class _DecimalEncoder(json.JSONEncoder):
    """JSON encoder that preserves Decimal as exact string representations."""

    def default(self, o: Any) -> Any:
        if isinstance(o, Decimal):
            return str(o)
        if isinstance(o, (date, datetime)):
            return o.isoformat()
        return super().default(o)


def serialize_metrics(metrics: dict[str, Any]) -> str:
    """Serialize a KPI metrics dictionary to a deterministic JSON string."""
    return json.dumps(metrics, cls=_DecimalEncoder, sort_keys=True)


def deserialize_metrics(metrics_json: str) -> dict[str, Any]:
    """Deserialize a stored metrics_json payload into a dictionary."""
    if not metrics_json:
        return {}
    return json.loads(metrics_json)


class ExecutiveSnapshot(Document):
    """Stores nightly aggregated read-only KPI snapshots for historical charts."""

    snapshot_date: str
    metrics_json: str
    generated_at: str

    def validate(self) -> None:
        if not getattr(self, "snapshot_date", None):
            raise ValueError("snapshot_date is required")
        if not getattr(self, "metrics_json", None):
            raise ValueError("metrics_json is required")
        # Ensure metrics_json is valid JSON
        json.loads(self.metrics_json)

    def get_metrics(self) -> dict[str, Any]:
        """Return the parsed metrics dictionary."""
        return deserialize_metrics(self.metrics_json)

    def set_metrics(self, metrics: dict[str, Any]) -> None:
        """Serialize and assign metrics_json."""
        self.metrics_json = serialize_metrics(metrics)
