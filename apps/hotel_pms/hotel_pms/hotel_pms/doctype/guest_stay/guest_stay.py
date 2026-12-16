from __future__ import annotations

from hotel_pms.services.frappe_compat import FrappeDocument, throw_validation_error


class GuestStay(FrappeDocument):
    def validate(self) -> None:
        if not self.get("consent_given"):
            throw_validation_error("Guest consent must be recorded at check-in.")
