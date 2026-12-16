from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar

from hotel_pms.services.folio_service import (
    InMemoryPMSStore,
)
from hotel_pms.services.folio_service import (
    get_inhouse_rooms as _get_inhouse_rooms,
)
from hotel_pms.services.folio_service import (
    post_room_charge as _post_room_charge,
)
from hotel_pms.services.folio_service import (
    update_room_charge_status as _update_room_charge_status,
)

F = TypeVar("F", bound=Callable[..., Any])

try:
    import frappe

    def _whitelist(fn: F) -> F:
        return frappe.whitelist()(fn)

    def _is_frappe_db_ready() -> bool:
        return bool(getattr(frappe, "db", None))

    def _require_pos_or_hotel_role() -> None:
        if _is_frappe_db_ready():
            frappe.only_for(("Waiter", "Restaurant Manager", "Front Desk", "Hotel Manager", "System Manager"))
except ImportError:

    def _whitelist(fn: F) -> F:
        return fn

    def _is_frappe_db_ready() -> bool:
        return False

    def _require_pos_or_hotel_role() -> None:
        return None


API_VERSION = "v1"

_DEFAULT_STORE: InMemoryPMSStore | None = None


def set_store(store: InMemoryPMSStore | None) -> None:
    """Inject an InMemoryPMSStore for standalone execution or unit testing."""
    global _DEFAULT_STORE
    _DEFAULT_STORE = store


def get_store() -> InMemoryPMSStore | None:
    """Return the injected store if present, or a default InMemoryPMSStore outside Frappe."""
    global _DEFAULT_STORE
    if _is_frappe_db_ready():
        return _DEFAULT_STORE
    if _DEFAULT_STORE is None:
        _DEFAULT_STORE = InMemoryPMSStore()
    return _DEFAULT_STORE


@_whitelist
def get_inhouse_rooms() -> list[dict[str, str]]:
    """v1: Return currently occupied rooms with only room_number and guest_display_name."""
    _require_pos_or_hotel_role()
    return _get_inhouse_rooms(store=get_store())


@_whitelist
def post_room_charge(payload: dict[str, Any]) -> dict[str, str]:
    """v1: Post a room-service order as a Folio Charge on the guest's open Folio."""
    _require_pos_or_hotel_role()
    return _post_room_charge(payload, store=get_store())


@_whitelist
def update_room_charge_status(
    idempotency_key: str,
    status: str,
    version: int = 1,
) -> dict[str, str]:
    """v1: Update status or void a posted Folio Charge with monotonic version protection."""
    _require_pos_or_hotel_role()
    return _update_room_charge_status(
        idempotency_key=idempotency_key,
        status=status,
        version=version,
        store=get_store(),
    )
