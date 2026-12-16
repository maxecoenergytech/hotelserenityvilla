from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any, Callable, Protocol

from restaurant_pos.restaurant_pos.doctype.integration_log.integration_log import (
    IntegrationLog,
)

try:
    import frappe
except ImportError:  # pragma: no cover
    frappe = None  # type: ignore[assignment]


CONTRACT_VERSION = "v1"

_ORDER_STATUS_TO_CONTRACT = {
    "Draft": "Placed",
    "Placed": "Placed",
    "Preparing": "Preparing",
    "Ready": "Preparing",
    "Served": "Served",
    "Paid": "Served",
    "Void": "Void",
}


class RoomNotInHouseError(ValueError):
    """Raised when a Room order targets a room that is not currently in-house."""


class HotelSyncError(RuntimeError):
    """Raised when syncing with hotel_pms fails."""


class HotelPmsClient(Protocol):
    """Contract v1 client interface for one-way calls to hotel_pms.public_api."""

    def get_inhouse_rooms(self) -> list[dict[str, str]]: ...

    def post_room_charge(self, payload: dict[str, Any]) -> dict[str, Any]: ...

    def update_room_charge_status(
        self, idempotency_key: str, status: str, version: int = 1
    ) -> dict[str, Any]: ...


class DefaultHotelPmsClient:
    """Production client delegating strictly to hotel_pms.public_api."""

    @staticmethod
    def _api():
        from hotel_pms import public_api  # lazy import: strict one-way boundary

        return public_api

    def get_inhouse_rooms(self) -> list[dict[str, str]]:
        return self._api().get_inhouse_rooms()

    def post_room_charge(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._api().post_room_charge(payload)

    def update_room_charge_status(
        self, idempotency_key: str, status: str, version: int = 1
    ) -> dict[str, Any]:
        return self._api().update_room_charge_status(
            idempotency_key=idempotency_key, status=status, version=version
        )


def compute_payload_hash(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def map_order_status_to_contract(status: str) -> str:
    return _ORDER_STATUS_TO_CONTRACT.get(status, "Placed")


def build_room_charge_payload(order: Any) -> dict[str, Any]:
    items_payload = []
    for item in getattr(order, "items", None) or []:
        if getattr(item, "kitchen_status", "New") == "Void":
            continue
        items_payload.append(
            {
                "item_code": getattr(item, "item_code", ""),
                "item_name": getattr(item, "item_name", ""),
                "qty": float(getattr(item, "qty", 0)),
                "rate": float(getattr(item, "rate", 0)),
                "amount": float(getattr(item, "amount", 0)),
            }
        )

    order_time = getattr(order, "order_time", None)
    if isinstance(order_time, datetime):
        order_time_str = order_time.isoformat()
    elif order_time:
        order_time_str = str(order_time)
    else:
        order_time_str = datetime.now(UTC).isoformat()

    order_id = getattr(order, "name", "")
    idempotency_key = getattr(order, "idempotency_key", None) or f"POS-{order_id}"

    return {
        "idempotency_key": idempotency_key,
        "order_id": order_id,
        "room_number": getattr(order, "room_number", ""),
        "items": items_payload,
        "net_amount": float(getattr(order, "net_total", 0)),
        "tax_amount": float(getattr(order, "tax_total", 0)),
        "order_time": order_time_str,
        "status": map_order_status_to_contract(getattr(order, "status", "Placed")),
        "version": int(getattr(order, "sync_version", 1) or 1),
    }


class HotelSyncService:
    """Manages non-blocking one-way Room-Order sync to hotel_pms.public_api."""

    def __init__(
        self,
        client: HotelPmsClient | None = None,
        *,
        max_retries: int = 3,
        base_backoff_seconds: float = 2.0,
        enqueue_fn: Callable[..., Any] | None = None,
        logs: list[IntegrationLog] | None = None,
    ) -> None:
        self.client: HotelPmsClient = client or DefaultHotelPmsClient()
        self.max_retries = max_retries
        self.base_backoff_seconds = base_backoff_seconds
        self.enqueue_fn = enqueue_fn
        self.logs: list[IntegrationLog] = logs if logs is not None else []
        self._outbox_tasks: list[tuple[str, Any, IntegrationLog]] = []

    def get_inhouse_rooms(self) -> list[dict[str, str]]:
        return self.client.get_inhouse_rooms()

    def validate_room_inhouse(self, room_number: str) -> str:
        if not room_number:
            raise RoomNotInHouseError("Room number is required for Room orders.")
        rooms = self.get_inhouse_rooms()
        for room in rooms:
            if str(room.get("room_number", "")).strip() == str(room_number).strip():
                return str(room.get("guest_display_name", ""))
        raise RoomNotInHouseError(f"Room {room_number} is not currently in-house.")

    def _create_log(
        self,
        *,
        reference_name: str,
        idempotency_key: str,
        payload: dict[str, Any],
    ) -> IntegrationLog:
        log = IntegrationLog(
            event_id=f"EVT-{uuid.uuid4().hex[:12].upper()}",
            direction="Outbound",
            contract_version=CONTRACT_VERSION,
            reference_doctype="Table Order",
            reference_name=reference_name,
            idempotency_key=idempotency_key,
            payload_hash=compute_payload_hash(payload),
            payload=json.dumps(payload, sort_keys=True, default=str),
            status="Pending",
            retry_count=0,
            max_retries=self.max_retries,
            next_retry_at=None,
            error="",
        )
        log.validate()
        self.logs.append(log)
        self._persist_log_to_frappe(log)
        return log

    @staticmethod
    def _persist_log_to_frappe(log: IntegrationLog) -> None:
        if frappe is None or not getattr(frappe, "db", None):  # pragma: no cover
            return
        doc = frappe.get_doc(
            {
                "doctype": "Integration Log",
                "event_id": log.event_id,
                "direction": log.direction,
                "contract_version": log.contract_version,
                "reference_doctype": log.reference_doctype,
                "reference_name": log.reference_name,
                "idempotency_key": log.idempotency_key,
                "payload_hash": log.payload_hash,
                "payload": log.payload,
                "status": log.status,
                "retry_count": log.retry_count,
                "max_retries": log.max_retries,
                "next_retry_at": log.next_retry_at,
                "error": log.error,
            }
        )
        doc.insert(ignore_permissions=True)

    def _record_failure(
        self,
        order: Any,
        log: IntegrationLog,
        exc: Exception,
        *,
        now: datetime | None = None,
    ) -> None:
        current_time = now or datetime.now(UTC)
        log.retry_count = int(getattr(log, "retry_count", 0)) + 1
        log.error = str(exc)

        if log.retry_count < log.max_retries:
            delay_seconds = self.base_backoff_seconds * (2 ** (log.retry_count - 1))
            log.status = "Retrying"
            log.next_retry_at = current_time + timedelta(seconds=delay_seconds)
            if getattr(order, "hotel_sync_status", None) != "Voided":
                order.hotel_sync_status = "Pending"
        else:
            log.status = "Failed"
            log.next_retry_at = None
            order.hotel_sync_status = "Failed"

    def enqueue_room_charge(
        self, order: Any, *, immediate: bool = False
    ) -> IntegrationLog:
        payload = build_room_charge_payload(order)
        log = self._create_log(
            reference_name=getattr(order, "name", ""),
            idempotency_key=payload["idempotency_key"],
            payload=payload,
        )
        self._outbox_tasks.append(("post", order, log))

        if immediate:
            return self.sync_room_charge(order, log=log)

        if self.enqueue_fn is not None:
            self.enqueue_fn(self.sync_room_charge, order, log=log)
        elif frappe is not None and getattr(frappe, "db", None):  # pragma: no cover
            frappe.enqueue(
                "restaurant_pos.integrations.hotel_sync.process_room_charge_job",
                queue="default",
                order_name=order.name,
                event_id=log.event_id,
                enqueue_after_commit=True,
            )
        return log

    def sync_room_charge(
        self,
        order: Any,
        log: IntegrationLog | None = None,
        *,
        now: datetime | None = None,
    ) -> IntegrationLog:
        payload = build_room_charge_payload(order)
        if log is None:
            log = self._create_log(
                reference_name=getattr(order, "name", ""),
                idempotency_key=payload["idempotency_key"],
                payload=payload,
            )

        try:
            result = self.client.post_room_charge(payload)
            status = result.get("status")
            if status not in ("created", "duplicate"):
                raise HotelSyncError(f"Unexpected post_room_charge response: {result}")
            order.hotel_sync_status = "Synced"
            order.folio_charge_id = result.get("folio_charge_id")
            log.status = "Success"
            log.error = ""
            log.next_retry_at = None
        except Exception as exc:
            self._record_failure(order, log, exc, now=now)
        return log

    def enqueue_status_update(
        self,
        order: Any,
        status: str,
        *,
        immediate: bool = False,
    ) -> IntegrationLog:
        contract_status = map_order_status_to_contract(status)
        order.sync_version = int(getattr(order, "sync_version", 1) or 1) + 1
        idempotency_key = getattr(order, "idempotency_key", None) or f"POS-{order.name}"
        payload = {
            "idempotency_key": idempotency_key,
            "status": contract_status,
            "version": order.sync_version,
        }
        log = self._create_log(
            reference_name=getattr(order, "name", ""),
            idempotency_key=idempotency_key,
            payload=payload,
        )
        self._outbox_tasks.append(("status", order, log))

        if immediate:
            return self.sync_order_status(order, contract_status, log=log)

        if self.enqueue_fn is not None:
            self.enqueue_fn(self.sync_order_status, order, contract_status, log=log)
        elif frappe is not None and getattr(frappe, "db", None):  # pragma: no cover
            frappe.enqueue(
                "restaurant_pos.integrations.hotel_sync.process_status_update_job",
                queue="default",
                order_name=order.name,
                status=contract_status,
                version=order.sync_version,
                event_id=log.event_id,
                enqueue_after_commit=True,
            )
        return log

    def sync_order_status(
        self,
        order: Any,
        status: str,
        log: IntegrationLog | None = None,
        *,
        now: datetime | None = None,
    ) -> IntegrationLog:
        contract_status = map_order_status_to_contract(status)
        idempotency_key = getattr(order, "idempotency_key", None) or f"POS-{order.name}"
        version = int(getattr(order, "sync_version", 1) or 1)
        payload = {
            "idempotency_key": idempotency_key,
            "status": contract_status,
            "version": version,
        }
        if log is None:
            log = self._create_log(
                reference_name=getattr(order, "name", ""),
                idempotency_key=idempotency_key,
                payload=payload,
            )

        try:
            result = self.client.update_room_charge_status(
                idempotency_key=idempotency_key,
                status=contract_status,
                version=version,
            )
            res_status = result.get("status")
            if res_status not in ("updated", "voided", "ignored_stale"):
                raise HotelSyncError(
                    f"Unexpected update_room_charge_status response: {result}"
                )
            if contract_status == "Void" and res_status in ("voided", "updated"):
                order.hotel_sync_status = "Voided"
            elif res_status != "ignored_stale":
                order.hotel_sync_status = "Synced"
            if result.get("folio_charge_id"):
                order.folio_charge_id = result["folio_charge_id"]
            log.status = "Success"
            log.error = ""
            log.next_retry_at = None
        except Exception as exc:
            self._record_failure(order, log, exc, now=now)
        return log

    def process_pending_outbox(self, now: datetime | None = None) -> int:
        current_time = now or datetime.now(UTC)
        processed = 0
        for kind, order, log in self._outbox_tasks:
            if log.status not in ("Pending", "Retrying"):
                continue
            if log.next_retry_at is not None and log.next_retry_at > current_time:
                continue
            processed += 1
            if kind == "post":
                self.sync_room_charge(order, log=log, now=current_time)
            elif kind == "status":
                payload = json.loads(log.payload)
                self.sync_order_status(
                    order, payload["status"], log=log, now=current_time
                )
        return processed


def process_pending_outbox() -> int:  # pragma: no cover - Frappe scheduler entrypoint
    if frappe is None or not getattr(frappe, "db", None):
        return 0
    return 0
