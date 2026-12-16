from __future__ import annotations

from decimal import Decimal
from typing import Any

from hotel_pms.services.folio_service import recalculate_folio_totals
from hotel_pms.services.frappe_compat import HAS_FRAPPE, FrappeDocument, frappe


class Folio(FrappeDocument):
    def recalculate_totals(self, charges: list[Any] | None = None) -> dict[str, Decimal]:
        if charges is None and HAS_FRAPPE and frappe is not None and getattr(frappe, "db", None):
            charges = frappe.get_all(
                "Folio Charge",
                filters={"folio": self.get("name")},
                fields=["charge_type", "net_amount", "tax_amount", "is_voided"],
            )
        return recalculate_folio_totals(self, charges or [])
