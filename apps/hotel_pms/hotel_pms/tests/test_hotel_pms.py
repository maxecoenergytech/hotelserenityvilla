from __future__ import annotations

import ast
import json
import sys
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[2]
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from hotel_pms import public_api  # noqa: E402
from hotel_pms.hotel_pms.doctype.guest_id_document.guest_id_document import (  # noqa: E402
    GuestIDDocument,
)
from hotel_pms.hotel_pms.doctype.reservation.reservation import Reservation  # noqa: E402
from hotel_pms.services.commission_service import (  # noqa: E402
    build_commission_entry,
    calculate_commission_amount,
    transition_commission_status,
)
from hotel_pms.services.folio_service import (  # noqa: E402
    InMemoryPMSStore,
    RoomNotInHouseError,
)
from hotel_pms.services.id_document_service import (  # noqa: E402
    decrypt_id_number,
    encrypt_id_number,
    is_retention_expired,
    mask_id_number,
    record_view_access,
)
from hotel_pms.services.reservation_service import (  # noqa: E402
    MissingBookingSourceError,
    ReservationOverlapError,
    calculate_stay_amount,
    validate_reservation,
)


class TestReservationAndRates(unittest.TestCase):
    def test_mandatory_booking_source(self) -> None:
        res = Reservation(
            {
                "guest": "CUST-001",
                "traveller_name": "Asha Rao",
                "room_type": "Deluxe",
                "room": "101",
                "check_in_date": "2026-12-20",
                "check_out_date": "2026-12-22",
                "status": "Confirmed",
            }
        )
        with self.assertRaises(MissingBookingSourceError):
            validate_reservation(res)

    def test_overlap_rejected_for_active_bookings(self) -> None:
        existing = [
            {
                "name": "RES-2026-00001",
                "room": "101",
                "check_in_date": "2026-12-20",
                "check_out_date": "2026-12-23",
                "status": "Confirmed",
            }
        ]
        overlapping = {
            "name": "RES-2026-00002",
            "room": "101",
            "check_in_date": "2026-12-22",
            "check_out_date": "2026-12-24",
            "status": "Confirmed",
            "booking_source": "Walk-in",
        }
        with self.assertRaises(ReservationOverlapError):
            validate_reservation(overlapping, existing_reservations=existing)

    def test_same_day_turnover_and_cancelled_ignored(self) -> None:
        existing = [
            {
                "name": "RES-2026-00001",
                "room": "101",
                "check_in_date": "2026-12-20",
                "check_out_date": "2026-12-23",
                "status": "Confirmed",
            },
            {
                "name": "RES-2026-00002",
                "room": "101",
                "check_in_date": "2026-12-23",
                "check_out_date": "2026-12-25",
                "status": "Cancelled",
            },
        ]
        next_booking = {
            "name": "RES-2026-00003",
            "room": "101",
            "check_in_date": "2026-12-23",
            "check_out_date": "2026-12-25",
            "status": "Confirmed",
            "booking_source": "Direct Website",
        }
        booking_source = {
            "source_name": "Direct Website",
            "collection_model": "Guest Pays Hotel",
            "default_discount_rate": "5.00",
            "default_commission_rate": "0.00",
        }
        snapshot = validate_reservation(
            next_booking,
            existing_reservations=existing,
            booking_source_doc=booking_source,
        )
        self.assertIsNotNone(snapshot)
        assert snapshot is not None
        self.assertEqual(snapshot["discount_rate"], "5.00")

    def test_rate_plan_weekday_weekend_decimal_precision(self) -> None:
        # 2026-12-17 is Thursday (weekday), 2026-12-18 is Friday (weekend), 2026-12-19 is Saturday (weekend)
        plans = [
            {
                "valid_from": "2026-12-01",
                "valid_to": "2026-12-31",
                "weekday_rate": "4100.33",
                "weekend_rate": "5250.67",
                "is_active": 1,
            }
        ]
        total = calculate_stay_amount(
            check_in_date="2026-12-17",
            check_out_date="2026-12-20",
            base_rate="3500.00",
            rate_plans=plans,
        )
        self.assertIsInstance(total, Decimal)
        self.assertEqual(total, Decimal("14601.67"))


class TestPublicAPIv1(unittest.TestCase):
    def setUp(self) -> None:
        self.store = InMemoryPMSStore()
        self.store.register_inhouse_stay(
            room_number="101",
            guest_display_name="Asha Rao",
            extra_guest_data={
                "phone": "+91-9999999999",
                "email": "asha@example.com",
                "id_number": "123456789012",
            },
        )
        public_api.set_store(self.store)

    def tearDown(self) -> None:
        public_api.set_store(None)

    def test_get_inhouse_rooms_privacy(self) -> None:
        rooms = public_api.get_inhouse_rooms()
        self.assertEqual(rooms, [{"room_number": "101", "guest_display_name": "Asha Rao"}])
        self.assertEqual(set(rooms[0].keys()), {"room_number", "guest_display_name"})

    def test_post_room_charge_idempotency_and_inhouse_validation(self) -> None:
        payload = {
            "idempotency_key": "POS-ORD-1001",
            "order_id": "ORD-1001",
            "room_number": "101",
            "items": [{"item_code": "ITEM-1", "item_name": "Masala Chai", "qty": 2, "rate": 100, "amount": 200}],
            "net_amount": "200.00",
            "tax_amount": "10.00",
            "order_time": "2026-12-16T10:30:00Z",
            "status": "Placed",
            "version": 1,
        }
        first = public_api.post_room_charge(payload)
        self.assertEqual(first["status"], "created")

        duplicate = public_api.post_room_charge(payload)
        self.assertEqual(duplicate["status"], "duplicate")
        self.assertEqual(duplicate["folio_charge_id"], first["folio_charge_id"])

        folio = self.store.folios["FOLIO-101"]
        self.assertEqual(folio["total_restaurant_charges"], Decimal("200.00"))
        self.assertEqual(folio["total_tax"], Decimal("10.00"))
        self.assertEqual(folio["grand_total"], Decimal("210.00"))

        non_inhouse_payload = dict(payload, idempotency_key="POS-ORD-1002", room_number="999")
        with self.assertRaises(RoomNotInHouseError):
            public_api.post_room_charge(non_inhouse_payload)

    def test_update_room_charge_status_version_ordering_and_void_reversal(self) -> None:
        payload = {
            "idempotency_key": "POS-ORD-2001",
            "order_id": "ORD-2001",
            "room_number": "101",
            "items": [{"item_code": "ITEM-2", "item_name": "Thali", "qty": 1, "rate": 500, "amount": 500}],
            "net_amount": "500.00",
            "tax_amount": "25.00",
            "order_time": "2026-12-16T12:00:00Z",
            "status": "Placed",
            "version": 2,
        }
        created = public_api.post_room_charge(payload)
        stale = public_api.update_room_charge_status("POS-ORD-2001", "Preparing", version=2)
        self.assertEqual(stale["status"], "ignored_stale")

        updated = public_api.update_room_charge_status("POS-ORD-2001", "Served", version=3)
        self.assertEqual(updated["status"], "updated")

        voided = public_api.update_room_charge_status("POS-ORD-2001", "Void", version=4)
        self.assertEqual(voided["status"], "voided")
        self.assertEqual(voided["folio_charge_id"], created["folio_charge_id"])

        folio = self.store.folios["FOLIO-101"]
        self.assertEqual(folio["total_restaurant_charges"], Decimal("0.00"))
        self.assertEqual(folio["grand_total"], Decimal("0.00"))


class TestCommissionService(unittest.TestCase):
    def test_commission_room_charges_only_and_snapshot_immutability(self) -> None:
        booking_source = {
            "source_name": "Booking.com",
            "collection_model": "Platform Collects",
            "default_discount_rate": "0.00",
            "default_commission_rate": "15.00",
        }
        reservation = {
            "name": "RES-2026-00010",
            "room": "101",
            "check_in_date": "2026-12-20",
            "check_out_date": "2026-12-22",
            "status": "Checked Out",
            "booking_source": "Booking.com",
            "booking_partner": "Booking.com OTA",
        }
        validate_reservation(reservation, booking_source_doc=booking_source)

        # Mutate master booking_source rate later; existing reservation snapshot must remain 15.00%.
        booking_source["default_commission_rate"] = "22.00"
        validate_reservation(reservation, booking_source_doc=booking_source)
        snapshot = json.loads(reservation["applied_rule_snapshot"])
        self.assertEqual(snapshot["commission_rate"], "15.00")

        charges = [
            {"charge_type": "Room", "net_amount": "8000.00", "tax_amount": "960.00", "is_voided": 0},
            {"charge_type": "Restaurant", "net_amount": "1500.00", "tax_amount": "75.00", "is_voided": 0},
            {"charge_type": "Extra", "net_amount": "500.00", "tax_amount": "60.00", "is_voided": 0},
            {"charge_type": "Room", "net_amount": "1000.00", "tax_amount": "120.00", "is_voided": 1},
        ]
        amount = calculate_commission_amount(reservation, charges, sales_invoice_submitted=True)
        self.assertEqual(amount, Decimal("1200.00"))

        entry = build_commission_entry(reservation, charges, sales_invoice="SINV-0001")
        self.assertIsNotNone(entry)
        assert entry is not None
        self.assertEqual(entry["status"], "Accrued")
        transition_commission_status(entry, "Approved")
        transition_commission_status(entry, "Paid", payment_reference="JE-2026-001")
        self.assertEqual(entry["status"], "Paid")

    def test_zero_commission_on_cancelled_or_noshow(self) -> None:
        charges = [{"charge_type": "Room", "net_amount": "5000.00", "is_voided": 0}]
        for status in ("Cancelled", "No Show"):
            res = {
                "name": "RES-X",
                "status": status,
                "booking_source": "OTA",
                "applied_commission_rate": "15.00",
            }
            self.assertEqual(calculate_commission_amount(res, charges), Decimal("0.00"))
            self.assertIsNone(build_commission_entry(res, charges))


class TestGuestIDDocument(unittest.TestCase):
    def test_masking_encryption_and_view_audit_logging(self) -> None:
        masked, last_4 = mask_id_number("1234 5678 9012")
        self.assertEqual(masked, "********9012")
        self.assertEqual(last_4, "9012")

        token = encrypt_id_number("123456789012", secret_key="unit-test-secret")
        self.assertNotIn("123456789012", token)
        self.assertEqual(decrypt_id_number(token, secret_key="unit-test-secret"), "123456789012")

        doc = GuestIDDocument(
            {
                "name": "GID-2026-00001",
                "id_type": "Aadhaar",
                "id_number": "123456789012",
                "retention_date": "2026-12-01",
            }
        )
        doc.validate()
        self.assertEqual(doc.get_masked_id(), "****9012")

        entry = doc.log_view(viewed_by="frontdesk@hotel.local", reason="Check-in verification")
        self.assertEqual(entry["viewed_by"], "frontdesk@hotel.local")
        logs = json.loads(doc.view_access_log)
        self.assertEqual(len(logs), 1)

        audit_store: list[dict[str, str]] = []
        record_view_access("GID-2026-00001", "manager@hotel.local", "Audit", audit_log_store=audit_store)
        self.assertEqual(len(audit_store), 1)
        self.assertTrue(is_retention_expired("2026-12-01", as_of_date=date(2026, 12, 16)))

    def test_no_restaurant_pos_import(self) -> None:
        for py_file in (APP_ROOT / "hotel_pms").rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertFalse(
                            alias.name.startswith("restaurant_pos"),
                            msg=f"Forbidden import {alias.name} in {py_file}",
                        )
                elif isinstance(node, ast.ImportFrom) and node.module:
                    self.assertFalse(
                        node.module.startswith("restaurant_pos"),
                        msg=f"Forbidden import {node.module} in {py_file}",
                    )


if __name__ == "__main__":
    unittest.main()
