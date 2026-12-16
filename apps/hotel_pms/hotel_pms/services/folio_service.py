from __future__ import annotations

import json
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from hotel_pms.services.decimal_utils import ZERO, quantize_money, to_decimal

VALID_CHARGE_TYPES = frozenset({"Room", "Restaurant", "Extra", "Advance", "Discount"})
VALID_ORDER_STATUSES = frozenset({"Placed", "Preparing", "Served", "Void"})


class RoomNotInHouseError(ValueError):
    """Raised when a room-service charge targets a room that is not currently in-house."""


class InvalidPayloadError(ValueError):
    """Raised when an integration payload is missing required fields or has invalid values."""


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _set(obj: Any, key: str, value: Any) -> None:
    if isinstance(obj, dict):
        obj[key] = value
    else:
        setattr(obj, key, value)


def recalculate_folio_totals(folio: Any, charges: list[Any]) -> dict[str, Decimal]:
    """Recalculate all Folio monetary totals from non-voided Folio Charges using Decimal."""
    total_room = ZERO
    total_restaurant = ZERO
    total_extra = ZERO
    total_discounts = ZERO
    total_advances = ZERO
    total_tax = ZERO

    for charge in charges:
        if _get(charge, "is_voided", 0):
            continue

        charge_type = _get(charge, "charge_type")
        net_amount = to_decimal(_get(charge, "net_amount", ZERO))
        tax_amount = to_decimal(_get(charge, "tax_amount", ZERO))

        if charge_type == "Room":
            total_room += net_amount
            total_tax += tax_amount
        elif charge_type == "Restaurant":
            total_restaurant += net_amount
            total_tax += tax_amount
        elif charge_type == "Extra":
            total_extra += net_amount
            total_tax += tax_amount
        elif charge_type == "Discount":
            total_discounts += net_amount
        elif charge_type == "Advance":
            total_advances += net_amount

    total_room = quantize_money(total_room)
    total_restaurant = quantize_money(total_restaurant)
    total_extra = quantize_money(total_extra)
    total_discounts = quantize_money(total_discounts)
    total_advances = quantize_money(total_advances)
    total_tax = quantize_money(total_tax)

    grand_total = quantize_money(
        total_room + total_restaurant + total_extra + total_tax - total_discounts
    )
    balance_due = quantize_money(grand_total - total_advances)

    totals = {
        "total_room_charges": total_room,
        "total_restaurant_charges": total_restaurant,
        "total_extra_charges": total_extra,
        "total_discounts": total_discounts,
        "total_advances": total_advances,
        "total_tax": total_tax,
        "grand_total": grand_total,
        "balance_due": balance_due,
    }
    for field, value in totals.items():
        _set(folio, field, value)

    return totals


class InMemoryPMSStore:
    """Thread-safe/test-friendly in-memory store mirroring Hotel PMS Folio & Stay state."""

    def __init__(self) -> None:
        self.inhouse_stays: dict[str, dict[str, Any]] = {}
        self.folios: dict[str, dict[str, Any]] = {}
        self.charges_by_id: dict[str, dict[str, Any]] = {}
        self.charges_by_key: dict[str, str] = {}
        self._seq = 0

    def register_inhouse_stay(
        self,
        room_number: str,
        guest_display_name: str,
        folio_id: str | None = None,
        extra_guest_data: dict[str, Any] | None = None,
    ) -> str:
        folio_name = folio_id or f"FOLIO-{room_number}"
        stay_record = {
            "room_number": room_number,
            "guest_display_name": guest_display_name,
            "folio_id": folio_name,
            "status": "In House",
        }
        if extra_guest_data:
            stay_record.update(extra_guest_data)
        self.inhouse_stays[room_number] = stay_record
        if folio_name not in self.folios:
            self.folios[folio_name] = {
                "name": folio_name,
                "room": room_number,
                "status": "Open",
                "total_room_charges": ZERO,
                "total_restaurant_charges": ZERO,
                "total_extra_charges": ZERO,
                "total_discounts": ZERO,
                "total_advances": ZERO,
                "total_tax": ZERO,
                "grand_total": ZERO,
                "balance_due": ZERO,
            }
        return folio_name

    def check_out_room(self, room_number: str) -> None:
        stay = self.inhouse_stays.pop(room_number, None)
        if stay and stay["folio_id"] in self.folios:
            self.folios[stay["folio_id"]]["status"] = "Closed"

    def next_charge_id(self) -> str:
        self._seq += 1
        return f"FC-{self._seq:05d}"

    def get_folio_charges(self, folio_id: str) -> list[dict[str, Any]]:
        return [c for c in self.charges_by_id.values() if c["folio"] == folio_id]


def _validate_room_charge_payload(payload: dict[str, Any]) -> None:
    if not isinstance(payload, dict):
        raise InvalidPayloadError("Payload must be a dictionary.")

    required = ("idempotency_key", "order_id", "room_number", "items", "net_amount", "tax_amount", "order_time", "status")
    for field in required:
        if field not in payload or payload[field] is None or payload[field] == "":
            raise InvalidPayloadError(f"Missing required field: {field}")

    if payload["status"] not in VALID_ORDER_STATUSES:
        raise InvalidPayloadError(f"Invalid order status: {payload['status']}")

    if not isinstance(payload["items"], list):
        raise InvalidPayloadError("Field 'items' must be a list.")


def get_inhouse_rooms(store: InMemoryPMSStore | None = None) -> list[dict[str, str]]:
    """Return occupied rooms with only room_number and guest_display_name."""
    if store is not None:
        return [
            {
                "room_number": stay["room_number"],
                "guest_display_name": stay["guest_display_name"],
            }
            for stay in store.inhouse_stays.values()
            if stay.get("status") == "In House"
        ]

    import frappe  # pragma: no cover

    stays = frappe.get_all(
        "Guest Stay",
        filters={"status": "In House"},
        fields=["room", "guest"],
        order_by="room asc",
    )
    results: list[dict[str, str]] = []
    for stay in stays:
        guest_name = frappe.db.get_value("Customer", stay["guest"], "customer_name") or stay["guest"]
        results.append(
            {
                "room_number": str(stay["room"]),
                "guest_display_name": str(guest_name),
            }
        )
    return results


def post_room_charge(payload: dict[str, Any], store: InMemoryPMSStore | None = None) -> dict[str, str]:
    """Post a restaurant room-service charge onto the guest's open Folio idempotently."""
    _validate_room_charge_payload(payload)
    idempotency_key = str(payload["idempotency_key"])
    room_number = str(payload["room_number"])
    version = int(payload.get("version", 1))
    net_amount = quantize_money(payload["net_amount"])
    tax_amount = quantize_money(payload["tax_amount"])
    total_amount = quantize_money(net_amount + tax_amount)
    is_voided = 1 if payload["status"] == "Void" else 0

    if store is not None:
        existing_id = store.charges_by_key.get(idempotency_key)
        if existing_id:
            return {"status": "duplicate", "folio_charge_id": existing_id}

        stay = store.inhouse_stays.get(room_number)
        if not stay or stay.get("status") != "In House":
            raise RoomNotInHouseError(f"Room {room_number} is not currently in-house.")

        folio_id = stay["folio_id"]
        folio = store.folios.get(folio_id)
        if not folio or folio.get("status") != "Open":
            raise RoomNotInHouseError(f"Room {room_number} has no open Folio.")

        charge_id = store.next_charge_id()
        charge = {
            "name": charge_id,
            "folio": folio_id,
            "charge_type": "Restaurant",
            "description": f"Room Service Order {payload['order_id']}",
            "quantity": 1,
            "rate": net_amount,
            "net_amount": net_amount,
            "tax_amount": tax_amount,
            "total_amount": total_amount,
            "source_system": "restaurant_pos",
            "source_reference": str(payload["order_id"]),
            "idempotency_key": idempotency_key,
            "order_id": str(payload["order_id"]),
            "order_status": payload["status"],
            "order_time": str(payload["order_time"]),
            "version": version,
            "is_voided": is_voided,
            "voided_at": datetime.now(timezone.utc).isoformat() if is_voided else None,
            "items_json": json.dumps(payload["items"]),
        }
        store.charges_by_id[charge_id] = charge
        store.charges_by_key[idempotency_key] = charge_id
        recalculate_folio_totals(folio, store.get_folio_charges(folio_id))
        return {"status": "created", "folio_charge_id": charge_id}

    import frappe  # pragma: no cover

    existing = frappe.db.get_value("Folio Charge", {"idempotency_key": idempotency_key}, "name")
    if existing:
        return {"status": "duplicate", "folio_charge_id": str(existing)}

    stay = frappe.db.get_value(
        "Guest Stay",
        {"room": room_number, "status": "In House"},
        ["name", "guest"],
        as_dict=True,
    )
    if not stay:
        raise RoomNotInHouseError(f"Room {room_number} is not currently in-house.")

    folio_name = frappe.db.get_value("Folio", {"guest_stay": stay["name"], "status": "Open"}, "name")
    if not folio_name:
        raise RoomNotInHouseError(f"Room {room_number} has no open Folio.")

    doc = frappe.get_doc(
        {
            "doctype": "Folio Charge",
            "folio": folio_name,
            "charge_type": "Restaurant",
            "description": f"Room Service Order {payload['order_id']}",
            "quantity": 1,
            "rate": float(net_amount),
            "net_amount": float(net_amount),
            "tax_amount": float(tax_amount),
            "total_amount": float(total_amount),
            "source_system": "restaurant_pos",
            "source_reference": str(payload["order_id"]),
            "idempotency_key": idempotency_key,
            "order_id": str(payload["order_id"]),
            "order_status": payload["status"],
            "version": version,
            "is_voided": is_voided,
            "items_json": json.dumps(payload["items"]),
        }
    )
    doc.insert(ignore_permissions=True)
    folio_doc = frappe.get_doc("Folio", folio_name)
    folio_doc.recalculate_totals()
    folio_doc.save(ignore_permissions=True)
    return {"status": "created", "folio_charge_id": str(doc.name)}


def update_room_charge_status(
    idempotency_key: str,
    status: str,
    version: int = 1,
    store: InMemoryPMSStore | None = None,
) -> dict[str, str]:
    """Update status or void a Folio Charge with monotonic version protection."""
    if status not in VALID_ORDER_STATUSES:
        raise InvalidPayloadError(f"Invalid order status: {status}")

    version = int(version)

    if store is not None:
        charge_id = store.charges_by_key.get(idempotency_key)
        if not charge_id:
            raise KeyError(f"Folio Charge not found for idempotency_key={idempotency_key}")

        charge = store.charges_by_id[charge_id]
        current_version = int(charge.get("version", 1))
        if version <= current_version:
            return {"status": "ignored_stale", "folio_charge_id": charge_id}

        charge["version"] = version
        charge["order_status"] = status
        if status == "Void":
            charge["is_voided"] = 1
            charge["voided_at"] = datetime.now(timezone.utc).isoformat()
            folio = store.folios[charge["folio"]]
            recalculate_folio_totals(folio, store.get_folio_charges(charge["folio"]))
            return {"status": "voided", "folio_charge_id": charge_id}

        return {"status": "updated", "folio_charge_id": charge_id}

    import frappe  # pragma: no cover

    charge_name = frappe.db.get_value("Folio Charge", {"idempotency_key": idempotency_key}, "name")
    if not charge_name:
        raise KeyError(f"Folio Charge not found for idempotency_key={idempotency_key}")

    doc = frappe.get_doc("Folio Charge", charge_name)
    if version <= int(doc.version or 1):
        return {"status": "ignored_stale", "folio_charge_id": str(doc.name)}

    doc.version = version
    doc.order_status = status
    if status == "Void":
        doc.is_voided = 1
        doc.voided_at = frappe.utils.now_datetime()
        doc.save(ignore_permissions=True)
        folio_doc = frappe.get_doc("Folio", doc.folio)
        folio_doc.recalculate_totals()
        folio_doc.save(ignore_permissions=True)
        return {"status": "voided", "folio_charge_id": str(doc.name)}

    doc.save(ignore_permissions=True)
    return {"status": "updated", "folio_charge_id": str(doc.name)}
