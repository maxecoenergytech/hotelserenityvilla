from __future__ import annotations

import sys
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for app_dir in (
    ROOT / "apps" / "hotel_pms",
    ROOT / "apps" / "restaurant_pos",
    ROOT / "apps" / "executive_view",
):
    if str(app_dir) not in sys.path:
        sys.path.insert(0, str(app_dir))

from executive_view.reports.daily_activity import get_daily_activity_report  # noqa: E402
from executive_view.services.dashboard_service import get_executive_kpis  # noqa: E402
from hotel_pms import public_api  # noqa: E402
from hotel_pms.services.commission_service import calculate_commission_amount  # noqa: E402
from hotel_pms.services.folio_service import InMemoryPMSStore  # noqa: E402
from hotel_pms.services.id_document_service import (  # noqa: E402
    decrypt_id_number,
    encrypt_id_number,
    mask_id_number,
    record_view_access,
)
from hotel_pms.services.reservation_service import validate_reservation  # noqa: E402
from restaurant_pos.integrations.hotel_sync import DefaultHotelPmsClient, HotelSyncService  # noqa: E402
from restaurant_pos.services.pos_service import POSService  # noqa: E402


class TestEndToEndGuestJourney(unittest.TestCase):
    """Cross-app E2E test: Book -> Check-in -> ID -> Room Service -> Void -> Check-out -> Executive KPI."""

    def setUp(self) -> None:
        self.pms_store = InMemoryPMSStore()
        public_api.set_store(self.pms_store)

    def tearDown(self) -> None:
        public_api.set_store(None)

    def test_full_guest_journey_across_all_three_apps(self) -> None:
        # 1. Hotel: Validate booking source, dates, and non-overlapping reservation
        existing = [
            {
                "name": "RES-001",
                "room": "203",
                "check_in_date": "2026-12-10",
                "check_out_date": "2026-12-12",
                "status": "Checked Out",
                "booking_source": "Walk-in",
            }
        ]
        new_reservation = {
            "name": "RES-002",
            "room": "203",
            "check_in_date": "2026-12-16",
            "check_out_date": "2026-12-18",
            "status": "Confirmed",
            "booking_source": "Booking.com",
        }
        validate_reservation(
            new_reservation,
            existing_reservations=existing,
            booking_source_doc={"default_discount_rate": "0.00", "default_commission_rate": "10.00"},
        )

        # 2. Hotel: Check-in guest to Room 203 with open Folio + masked/encrypted ID
        self.pms_store.register_inhouse_stay(
            room_number="203",
            guest_display_name="Aarav Mehta",
            folio_id="FOL-203",
        )
        encrypted_id = encrypt_id_number("987654321012", secret_key="e2e-test-secret")
        masked, last4 = mask_id_number("987654321012")
        self.assertEqual(last4, "1012")
        self.assertEqual(masked, "********1012")
        self.assertEqual(decrypt_id_number(encrypted_id, secret_key="e2e-test-secret"), "987654321012")
        audit_logs: list[dict[str, str]] = []
        record_view_access("ID-203", viewed_by="frontdesk@hotel.local", reason="Check-in", audit_log_store=audit_logs)
        self.assertEqual(len(audit_logs), 1)

        # 3. Restaurant: Place a Room Service order through DefaultHotelPmsClient -> hotel_pms.public_api
        hotel_client = DefaultHotelPmsClient()
        inhouse = hotel_client.get_inhouse_rooms()
        self.assertEqual(inhouse, [{"room_number": "203", "guest_display_name": "Aarav Mehta"}])

        sync_service = HotelSyncService(client=hotel_client)
        pos = POSService(hotel_sync=sync_service)
        order = pos.create_order(
            outlet="Main Dining",
            order_type="Room",
            room_number="203",
            items=[
                {"item_code": "PANEER-TIKKA", "item_name": "Paneer Tikka", "qty": 2, "rate": "350.00"},
            ],
            sync_immediately=True,
        )
        self.assertEqual(order.hotel_sync_status, "Synced")
        self.assertEqual(order.net_total, 700.0)
        self.assertEqual(order.tax_total, 35.0)

        # Verify Folio now has the read-only Restaurant charge
        folio_charges = self.pms_store.get_folio_charges("FOL-203")
        self.assertEqual(len(folio_charges), 1)
        self.assertEqual(folio_charges[0]["source_system"], "restaurant_pos")
        self.assertEqual(folio_charges[0]["net_amount"], Decimal("700.00"))
        self.assertEqual(folio_charges[0]["tax_amount"], Decimal("35.00"))
        self.assertEqual(folio_charges[0]["total_amount"], Decimal("735.00"))

        # 4. Restaurant: Void the order and confirm Folio line is reversed via v1 contract
        pos.void_order(order.name, sync_immediately=True)
        folio_charges_after_void = self.pms_store.get_folio_charges("FOL-203")
        self.assertTrue(folio_charges_after_void[0]["is_voided"])

        # 5. Hotel: Commission calculated on net room charges only (e.g., 10% of 8000.00)
        commission = calculate_commission_amount(
            reservation={"status": "Checked Out", "applied_commission_rate": Decimal("10.00")},
            folio_charges=[{"charge_type": "Room", "net_amount": Decimal("8000.00"), "is_voided": False}],
            sales_invoice_submitted=True,
        )
        self.assertEqual(commission, Decimal("800.00"))

        # 6. Executive View: Read-only KPIs & Owner side-by-side daily activity report
        pms_store = self.pms_store

        class _E2EReadOnlySource:
            def get_hotel_summary(self, start_date: str, end_date: str) -> dict:
                inhouse_count = len(public_api.get_inhouse_rooms())
                return {
                    "room_revenue": Decimal("8000.00"),
                    "occupied_rooms": inhouse_count,
                    "total_rooms": 10,
                    "arrivals": 1,
                    "departures": 0,
                    "in_house_guests": inhouse_count,
                    "outstanding_folios": Decimal("0.00"),
                }

            def get_restaurant_summary(self, start_date: str, end_date: str) -> dict:
                return {
                    "restaurant_revenue": Decimal("0.00"),
                    "bills_total": 0,
                    "in_house_orders_count": len(pos.orders),
                }

            def get_accounts_summary(self, start_date: str, end_date: str) -> dict:
                return {
                    "money_received": Decimal("8000.00"),
                    "payables": Decimal("800.00"),
                    "gst_summary": {"cgst": Decimal("480.00"), "sgst": Decimal("480.00"), "igst": Decimal("0.00")},
                }

            def get_hrms_summary(self, start_date: str, end_date: str) -> dict:
                return {
                    "Hotel": {"headcount": 6, "present": 6, "on_leave": 0, "absent": 0, "staff_cost": Decimal("15000.00")},
                    "Restaurant": {"headcount": 6, "present": 5, "on_leave": 1, "absent": 0, "staff_cost": Decimal("12000.00")},
                }

        source = _E2EReadOnlySource()
        kpis = get_executive_kpis(
            date(2026, 12, 16),
            date(2026, 12, 16),
            user_roles=["Owner"],
            data_source=source,
        )
        self.assertEqual(kpis["revenue"]["total_revenue"], Decimal("8000.00"))
        self.assertEqual(kpis["hotel"]["occupancy_pct"], Decimal("10.00"))

        owner_report = get_daily_activity_report(
            date(2026, 12, 16),
            team="owner",
            user_roles=["Owner"],
            data_source=source,
        )
        self.assertIn("hotel", owner_report)
        self.assertIn("restaurant", owner_report)
        self.assertIn("staff_by_profit_centre", owner_report)


if __name__ == "__main__":
    unittest.main()
