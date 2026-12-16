from __future__ import annotations

from hotel_pms.services.commission_service import (
    InvalidCommissionTransitionError,
    transition_commission_status,
)
from hotel_pms.services.frappe_compat import FrappeDocument, throw_validation_error


class CommissionEntry(FrappeDocument):
    def transition(self, new_status: str, payment_reference: str | None = None) -> None:
        try:
            transition_commission_status(self, new_status, payment_reference=payment_reference)
        except InvalidCommissionTransitionError as exc:
            throw_validation_error(str(exc))
