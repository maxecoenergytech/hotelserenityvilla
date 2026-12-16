from __future__ import annotations

from hotel_pms.services.frappe_compat import FrappeDocument, throw_validation_error

VALID_TASK_STATUSES = frozenset({"Pending", "In Progress", "Completed", "Cancelled"})


class HousekeepingTask(FrappeDocument):
    def validate(self) -> None:
        status = self.get("status") or "Pending"
        if status not in VALID_TASK_STATUSES:
            throw_validation_error(f"Invalid housekeeping task status: {status}")
