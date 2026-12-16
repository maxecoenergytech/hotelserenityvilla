from __future__ import annotations

from hotel_pms.services.decimal_utils import ZERO, to_decimal
from hotel_pms.services.frappe_compat import FrappeDocument, throw_validation_error


class RoomType(FrappeDocument):
    def validate(self) -> None:
        if int(self.get("capacity") or 0) <= 0:
            throw_validation_error("Room Type capacity must be greater than zero.")
        if to_decimal(self.get("base_rate")) < ZERO:
            throw_validation_error("Room Type base rate cannot be negative.")
