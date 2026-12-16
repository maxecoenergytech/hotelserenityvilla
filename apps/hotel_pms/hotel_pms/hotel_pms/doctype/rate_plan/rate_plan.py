from __future__ import annotations

from hotel_pms.services.decimal_utils import ZERO, to_decimal
from hotel_pms.services.frappe_compat import FrappeDocument, throw_validation_error
from hotel_pms.services.reservation_service import parse_date


class RatePlan(FrappeDocument):
    def validate(self) -> None:
        if parse_date(self.get("valid_to")) < parse_date(self.get("valid_from")):
            throw_validation_error("Rate Plan valid_to must be on or after valid_from.")
        if to_decimal(self.get("weekday_rate")) < ZERO or to_decimal(self.get("weekend_rate")) < ZERO:
            throw_validation_error("Rate Plan rates cannot be negative.")
