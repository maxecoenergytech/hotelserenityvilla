from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from restaurant_pos.restaurant_pos.doctype.kot.kot import (
    VALID_KOT_STATUSES,
    KOT,
)


class KOTService:
    """Manages Kitchen Order Ticket (KOT) creation, station routing, and status updates."""

    def __init__(self, kots: dict[str, KOT] | None = None) -> None:
        self.kots: dict[str, KOT] = kots if kots is not None else {}
        self._counter = 0

    def _next_kot_name(self) -> str:
        self._counter += 1
        return f"KOT-2026-{self._counter:05d}"

    def create_kots_for_order(
        self, order: Any, default_station: str = "Main Kitchen"
    ) -> list[KOT]:
        grouped: dict[str, list[dict[str, Any]]] = {}
        for item in getattr(order, "items", None) or []:
            if getattr(item, "kitchen_status", "New") == "Void":
                continue
            station = getattr(item, "kitchen_station", None) or default_station
            grouped.setdefault(station, []).append(
                {
                    "item_code": getattr(item, "item_code", ""),
                    "item_name": getattr(item, "item_name", ""),
                    "qty": float(getattr(item, "qty", 0)),
                    "modifiers": getattr(item, "modifiers", "") or "",
                    "notes": getattr(item, "notes", "") or "",
                }
            )

        created: list[KOT] = []
        for station, station_items in grouped.items():
            kot_name = self._next_kot_name()
            kot = KOT(
                name=kot_name,
                table_order=getattr(order, "name", ""),
                outlet=getattr(order, "outlet", ""),
                kitchen_station=station,
                table_number=getattr(order, "table", None) or "",
                order_type=getattr(order, "order_type", "Dine-in"),
                status="New",
                items_json=json.dumps(station_items),
                created_at=datetime.now(UTC),
            )
            kot.validate()
            self.kots[kot_name] = kot
            created.append(kot)
        return created

    def get_kots_for_order(self, order_name: str) -> list[KOT]:
        return [k for k in self.kots.values() if k.table_order == order_name]

    def update_kot_status(
        self, kot_name: str, status: str, order: Any | None = None
    ) -> KOT:
        if status not in VALID_KOT_STATUSES:
            raise ValueError(f"Invalid KOT status: {status}")
        kot = self.kots.get(kot_name)
        if kot is None:
            raise KeyError(f"KOT not found: {kot_name}")
        kot.status = status
        kot.validate()

        if order is not None:
            for item in getattr(order, "items", None) or []:
                station = getattr(item, "kitchen_station", None) or "Main Kitchen"
                if station == kot.kitchen_station and item.kitchen_status != "Void":
                    item.kitchen_status = status
        return kot

    def update_table_for_order(self, order_name: str, new_table: str) -> None:
        for kot in self.get_kots_for_order(order_name):
            kot.table_number = new_table

    def void_kots_for_order(self, order_name: str) -> None:
        for kot in self.get_kots_for_order(order_name):
            kot.status = "Void"
