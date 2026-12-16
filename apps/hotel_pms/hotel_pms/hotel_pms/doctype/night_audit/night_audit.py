from __future__ import annotations

from hotel_pms.services.decimal_utils import ZERO, to_decimal
from hotel_pms.services.frappe_compat import FrappeDocument, throw_validation_error


class NightAudit(FrappeDocument):
    def validate(self) -> None:
        if not self.get("business_date"):
            throw_validation_error("Business Date is required for Night Audit.")
        if to_decimal(self.get("room_revenue")) < ZERO or to_decimal(self.get("tax_total")) < ZERO:
            throw_validation_error("Night Audit revenue and tax totals cannot be negative.")
