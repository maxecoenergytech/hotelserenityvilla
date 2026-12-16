from __future__ import annotations

from hotel_pms.services.decimal_utils import ZERO, quantize_money, to_decimal
from hotel_pms.services.folio_service import VALID_CHARGE_TYPES
from hotel_pms.services.frappe_compat import FrappeDocument, throw_validation_error


class FolioCharge(FrappeDocument):
    def validate(self) -> None:
        charge_type = self.get("charge_type")
        if charge_type not in VALID_CHARGE_TYPES:
            throw_validation_error(f"Invalid Folio Charge type: {charge_type}")
        net = to_decimal(self.get("net_amount"))
        tax = to_decimal(self.get("tax_amount"))
        if net < ZERO or tax < ZERO:
            throw_validation_error("Folio Charge amounts cannot be negative.")
        self.total_amount = quantize_money(net + tax)
