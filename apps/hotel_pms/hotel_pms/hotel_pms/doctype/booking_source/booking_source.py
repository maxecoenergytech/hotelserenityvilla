from __future__ import annotations

from hotel_pms.services.decimal_utils import ZERO, to_decimal
from hotel_pms.services.frappe_compat import FrappeDocument, throw_validation_error


class BookingSource(FrappeDocument):
    def validate(self) -> None:
        discount = to_decimal(self.get("default_discount_rate"))
        commission = to_decimal(self.get("default_commission_rate"))
        if discount < ZERO or commission < ZERO:
            throw_validation_error("Default discount and commission rates cannot be negative.")
