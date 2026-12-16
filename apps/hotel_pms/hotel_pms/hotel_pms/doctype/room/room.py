from __future__ import annotations

from hotel_pms.services.frappe_compat import FrappeDocument, throw_validation_error

VALID_ROOM_STATUSES = frozenset({"Available", "Occupied", "Dirty", "Cleaning", "Out of Order"})


class Room(FrappeDocument):
    def validate(self) -> None:
        status = self.get("status") or "Available"
        if status not in VALID_ROOM_STATUSES:
            throw_validation_error(f"Invalid room status: {status}")
