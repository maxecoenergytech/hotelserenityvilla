from __future__ import annotations

from typing import Any

from hotel_pms.services.frappe_compat import HAS_FRAPPE, FrappeDocument, frappe, throw_validation_error
from hotel_pms.services.reservation_service import (
    InvalidDateRangeError,
    MissingBookingSourceError,
    ReservationOverlapError,
    validate_reservation,
)


class Reservation(FrappeDocument):
    def validate(self) -> None:
        existing_reservations: list[Any] | None = None
        booking_source_doc: Any | None = None
        partner_rule: Any | None = None

        if HAS_FRAPPE and frappe is not None and getattr(frappe, "db", None):
            room = self.get("room")
            if room:
                # Lock room row to prevent concurrent overlapping inserts inside the transaction.
                frappe.db.sql("SELECT name FROM `tabRoom` WHERE name = %s FOR UPDATE", (room,))
                existing_reservations = frappe.get_all(
                    "Reservation",
                    filters={
                        "room": room,
                        "status": ["in", ["Draft", "Confirmed", "Checked In"]],
                    },
                    fields=["name", "room", "check_in_date", "check_out_date", "status"],
                )
            if self.get("booking_source"):
                booking_source_doc = frappe.get_doc("Booking Source", self.get("booking_source"))
            if self.get("booking_partner"):
                commission_rate = frappe.db.get_value(
                    "Sales Partner", self.get("booking_partner"), "commission_rate"
                )
                if commission_rate is not None:
                    partner_rule = {"discount_rate": 0, "commission_rate": commission_rate}

        try:
            validate_reservation(
                self,
                existing_reservations=existing_reservations,
                booking_source_doc=booking_source_doc,
                partner_rule=partner_rule,
            )
        except (MissingBookingSourceError, InvalidDateRangeError, ReservationOverlapError) as exc:
            throw_validation_error(str(exc))
