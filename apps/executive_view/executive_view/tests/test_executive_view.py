from __future__ import annotations

import json
import sys
import unittest
from decimal import Decimal
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[2]
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from executive_view.reports.daily_activity import get_daily_activity_report  # noqa: E402
from executive_view.services.dashboard_service import (  # noqa: E402
    InMemorySnapshotStore,
    can_view_salaries,
    check_drilldown_permission,
    generate_daily_snapshot,
    get_drilldown_target,
    get_executive_kpis,
    get_snapshot_history,
    quantize_money,
)


class StubReadOnlyDataSource:
    """Deterministic read-only summary source for executive_view unit tests."""

    def get_hotel_summary(self, start_date: str, end_date: str) -> dict:
        return {
            "room_revenue": Decimal("45000.505"),
            "total_rooms": 20,
            "occupied_rooms": 15,
            "arrivals": 6,
            "departures": 4,
            "in_house_guests": 28,
            "outstanding_folios_count": 3,
            "outstanding_folios_amount": Decimal("18250.75"),
            "booking_sources": [
                {
                    "category": "Online",
                    "source": "MakeMyTrip",
                    "bookings_count": 8,
                    "revenue": Decimal("24000.00"),
                },
                {
                    "category": "Offline",
                    "source": "Walk-in",
                    "bookings_count": 4,
                    "revenue": Decimal("12000.51"),
                },
                {
                    "category": "Offline",
                    "source": "Travel Agent",
                    "bookings_count": 3,
                    "revenue": Decimal("9000.00"),
                },
            ],
            "room_orders": [
                {
                    "room_number": "201",
                    "guest_name": "Aarav Sharma",
                    "order_count": 2,
                    "amount": Decimal("1450.00"),
                },
                {
                    "room_number": "305",
                    "guest_name": "Meera Nair",
                    "order_count": 1,
                    "amount": Decimal("650.25"),
                },
            ],
        }

    def get_restaurant_summary(self, start_date: str, end_date: str) -> dict:
        return {
            "restaurant_revenue": Decimal("15000.25"),
            "bills_total": 42,
            "bills_by_type": {"Dine-in": 28, "Takeaway": 11, "Room": 3},
            "in_house_orders_count": 3,
            "items_cooking_count": 5,
            "items_served_count": 96,
            "top_selling_items": [
                {
                    "item_code": "ITEM-002",
                    "item_name": "Masala Dosa",
                    "qty": 30,
                    "revenue": Decimal("4500.00"),
                },
                {
                    "item_code": "ITEM-001",
                    "item_name": "Paneer Tikka",
                    "qty": 20,
                    "revenue": Decimal("6400.25"),
                },
            ],
        }

    def get_accounts_summary(self, start_date: str, end_date: str) -> dict:
        return {
            "money_received": Decimal("52000.00"),
            "payables": Decimal("11400.50"),
            "gst_summary": {
                "cgst": Decimal("3210.10"),
                "sgst": Decimal("3210.10"),
                "igst": Decimal("540.00"),
            },
        }

    def get_hrms_summary(self, start_date: str, end_date: str) -> dict:
        return {
            "Hotel": {
                "headcount": 18,
                "present": 16,
                "on_leave": 1,
                "absent": 1,
                "staff_cost": Decimal("22500.00"),
            },
            "Restaurant": {
                "headcount": 14,
                "present": 13,
                "on_leave": 1,
                "absent": 0,
                "staff_cost": Decimal("17500.00"),
            },
        }


class TestExecutiveViewKPIs(unittest.TestCase):
    def setUp(self) -> None:
        self.source = StubReadOnlyDataSource()

    def test_kpi_aggregation_and_decimal_precision(self) -> None:
        kpis = get_executive_kpis(
            "2026-12-15",
            "2026-12-16",
            user_roles=("Owner",),
            data_source=self.source,
        )

        # 45000.505 rounds HALF_UP to 45000.51
        self.assertEqual(kpis["revenue"]["room_revenue"], Decimal("45000.51"))
        self.assertEqual(kpis["revenue"]["restaurant_revenue"], Decimal("15000.25"))
        self.assertEqual(kpis["revenue"]["total_revenue"], Decimal("60000.76"))
        self.assertIsInstance(kpis["revenue"]["room_revenue"], Decimal)
        self.assertEqual(kpis["hotel"]["occupancy_pct"], Decimal("75.00"))
        self.assertEqual(kpis["hotel"]["arrivals"], 6)
        self.assertEqual(kpis["hotel"]["departures"], 4)
        self.assertEqual(kpis["hotel"]["outstanding_folios"]["count"], 3)
        self.assertEqual(kpis["hotel"]["outstanding_folios"]["amount"], Decimal("18250.75"))

        # Top selling items sorted by revenue descending
        top_items = kpis["restaurant"]["top_selling_items"]
        self.assertEqual(top_items[0]["item_name"], "Paneer Tikka")
        self.assertEqual(top_items[0]["revenue"], Decimal("6400.25"))

        # GST summary
        gst = kpis["accounts"]["gst_summary"]
        self.assertEqual(gst["total_gst"], Decimal("6960.20"))

        # Booking sources sorted by revenue descending
        sources = kpis["booking_source_revenue"]
        self.assertEqual(sources[0]["source"], "MakeMyTrip")
        self.assertEqual(sources[0]["revenue"], Decimal("24000.00"))

        # Owner sees staff cost by profit centre
        self.assertEqual(
            kpis["staff_by_profit_centre"]["Hotel"]["staff_cost"], Decimal("22500.00")
        )
        self.assertEqual(
            kpis["staff_by_profit_centre"]["Restaurant"]["staff_cost"], Decimal("17500.00")
        )
        self.assertFalse(kpis["staff_by_profit_centre"]["Hotel"]["salary_redacted"])

    def test_invalid_date_range_raises(self) -> None:
        with self.assertRaises(ValueError):
            get_executive_kpis("2026-12-16", "2026-12-15", user_roles=("Owner",))

    def test_quantize_money_uses_round_half_up(self) -> None:
        self.assertEqual(quantize_money("10.005"), Decimal("10.01"))
        self.assertEqual(quantize_money(None), Decimal("0.00"))


class TestDailyActivityReport(unittest.TestCase):
    def setUp(self) -> None:
        self.source = StubReadOnlyDataSource()

    def test_restaurant_team_report(self) -> None:
        report = get_daily_activity_report(
            "2026-12-16",
            team="restaurant",
            user_roles=("Restaurant Manager",),
            data_source=self.source,
        )
        self.assertEqual(report["team"], "restaurant")
        self.assertEqual(report["restaurant"]["bills_total"], 42)
        self.assertEqual(report["restaurant"]["bills_by_type"]["Room"], 3)
        self.assertEqual(report["restaurant"]["in_house_orders_count"], 3)
        self.assertEqual(report["restaurant"]["sales_total"], Decimal("15000.25"))
        self.assertNotIn("hotel", report)

    def test_hotel_team_report(self) -> None:
        report = get_daily_activity_report(
            "2026-12-16",
            team="hotel",
            user_roles=("Front Desk",),
            data_source=self.source,
        )
        self.assertEqual(report["team"], "hotel")
        self.assertEqual(report["hotel"]["arrivals"], 6)
        self.assertEqual(report["hotel"]["occupancy_pct"], Decimal("75.00"))
        self.assertEqual(report["hotel"]["room_orders_total_amount"], Decimal("2100.25"))
        self.assertTrue(all(o["read_only"] for o in report["hotel"]["room_orders"]))
        self.assertNotIn("restaurant", report)

    def test_owner_side_by_side_report(self) -> None:
        report = get_daily_activity_report(
            "2026-12-16",
            team="owner",
            user_roles=("Owner",),
            data_source=self.source,
        )
        self.assertEqual(report["team"], "owner")
        self.assertIn("hotel", report)
        self.assertIn("restaurant", report)
        self.assertEqual(report["combined_revenue"]["total_revenue"], Decimal("60000.76"))
        self.assertEqual(
            report["staff_by_profit_centre"]["Hotel"]["staff_cost"], Decimal("22500.00")
        )
        self.assertEqual(report["accounts_position"]["money_received"], Decimal("52000.00"))

    def test_cross_team_access_denied(self) -> None:
        with self.assertRaises(PermissionError):
            get_daily_activity_report(
                "2026-12-16",
                team="hotel",
                user_roles=("Waiter",),
                data_source=self.source,
            )
        with self.assertRaises(PermissionError):
            get_daily_activity_report(
                "2026-12-16",
                team="restaurant",
                user_roles=("Front Desk",),
                data_source=self.source,
            )
        with self.assertRaises(PermissionError):
            get_daily_activity_report(
                "2026-12-16",
                team="owner",
                user_roles=("Hotel Manager",),
                data_source=self.source,
            )


class TestPermissionsAndSalaryRedaction(unittest.TestCase):
    def setUp(self) -> None:
        self.source = StubReadOnlyDataSource()

    def test_salary_visibility_roles(self) -> None:
        self.assertTrue(can_view_salaries(("Owner",)))
        self.assertTrue(can_view_salaries(("HR Manager",)))
        self.assertFalse(can_view_salaries(("Executive",)))
        self.assertFalse(can_view_salaries(("Department Head",)))
        self.assertFalse(can_view_salaries(("Hotel Manager",)))
        self.assertFalse(can_view_salaries(("Restaurant Manager",)))

    def test_executive_role_redacts_salaries_in_kpis(self) -> None:
        kpis = get_executive_kpis(
            "2026-12-16",
            user_roles=("Executive",),
            data_source=self.source,
        )
        self.assertIsNone(kpis["staff_by_profit_centre"]["Hotel"]["staff_cost"])
        self.assertIsNone(kpis["staff_by_profit_centre"]["Restaurant"]["staff_cost"])
        self.assertTrue(kpis["staff_by_profit_centre"]["Hotel"]["salary_redacted"])
        self.assertEqual(kpis["staff_by_profit_centre"]["Hotel"]["headcount"], 18)

    def test_non_executive_roles_blocked_from_dashboard(self) -> None:
        for role in ("Department Head", "Front Desk", "Waiter", "HR Manager"):
            with self.assertRaises(PermissionError):
                get_executive_kpis(
                    "2026-12-16",
                    user_roles=(role,),
                    data_source=self.source,
                )

    def test_drilldown_permissions(self) -> None:
        # Department Head can drill down to attendance, never payroll
        self.assertTrue(check_drilldown_permission(("Department Head",), "hrms_attendance"))
        with self.assertRaises(PermissionError):
            get_drilldown_target(("Department Head",), "staff_cost")

        # Hotel & Restaurant roles cannot see salaries
        with self.assertRaises(PermissionError):
            get_drilldown_target(("Hotel Manager",), "staff_cost")
        with self.assertRaises(PermissionError):
            get_drilldown_target(("Restaurant Manager",), "staff_cost")

        # HR Manager and Owner can drill down to staff_cost
        target = get_drilldown_target(("HR Manager",), "staff_cost")
        self.assertEqual(target["module"], "hrms_payroll")
        self.assertEqual(get_drilldown_target(("Owner",), "staff_cost")["module"], "hrms_payroll")

        # Executive without module role cannot drill down into hotel_pms
        with self.assertRaises(PermissionError):
            get_drilldown_target(("Executive",), "room_revenue")


class TestExecutiveSnapshot(unittest.TestCase):
    def setUp(self) -> None:
        self.source = StubReadOnlyDataSource()
        self.store = InMemorySnapshotStore()

    def test_nightly_snapshot_serialization_and_history(self) -> None:
        snap1 = generate_daily_snapshot(
            "2026-12-15",
            data_source=self.source,
            snapshot_store=self.store,
        )
        snap2 = generate_daily_snapshot(
            "2026-12-16",
            data_source=self.source,
            snapshot_store=self.store,
        )

        self.assertEqual(snap1.snapshot_date, "2026-12-15")
        self.assertEqual(snap2.snapshot_date, "2026-12-16")
        parsed = snap1.get_metrics()
        self.assertEqual(parsed["revenue"]["room_revenue"], "45000.51")

        # Owner retrieves full history including staff_cost
        owner_history = get_snapshot_history(
            "2026-12-15",
            "2026-12-16",
            user_roles=("Owner",),
            snapshot_store=self.store,
        )
        self.assertEqual(len(owner_history), 2)
        self.assertEqual(
            owner_history[0]["metrics"]["staff_by_profit_centre"]["Hotel"]["staff_cost"],
            "22500.00",
        )

        # Executive retrieves history with staff_cost redacted
        exec_history = get_snapshot_history(
            "2026-12-15",
            "2026-12-16",
            user_roles=("Executive",),
            snapshot_store=self.store,
        )
        self.assertEqual(len(exec_history), 2)
        self.assertIsNone(
            exec_history[0]["metrics"]["staff_by_profit_centre"]["Hotel"]["staff_cost"]
        )
        self.assertTrue(
            exec_history[0]["metrics"]["staff_by_profit_centre"]["Hotel"]["salary_redacted"]
        )


class TestFixtures(unittest.TestCase):
    def test_fixtures_are_valid_json_and_complete(self) -> None:
        fixtures_dir = APP_ROOT / "executive_view" / "fixtures"
        roles = json.loads((fixtures_dir / "roles.json").read_text(encoding="utf-8"))
        role_names = {r["role_name"] for r in roles}
        self.assertEqual(role_names, {"Owner", "Executive", "HR Manager", "Department Head"})

        cost_centers = json.loads((fixtures_dir / "cost_center.json").read_text(encoding="utf-8"))
        cc_names = {c["cost_center_name"] for c in cost_centers}
        self.assertEqual(cc_names, {"Hotel", "Restaurant"})

        hrms_tpl = json.loads(
            (fixtures_dir / "hrms_cost_center_template.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            set(hrms_tpl["profit_centres"].keys()),
            {"Hotel", "Restaurant"},
        )
        self.assertEqual(
            set(hrms_tpl["payroll_cost_center_rules"]["restricted_salary_roles"]),
            {"Owner", "HR Manager"},
        )


class TestWeeklyChartAndFoodCostAlert(unittest.TestCase):
    def test_weekly_revenue_series_and_food_cost_alert_triggered(self) -> None:
        class WeeklyStubSource(StubReadOnlyDataSource):
            def get_restaurant_summary(self, start_date: str, end_date: str) -> dict:
                base = super().get_restaurant_summary(start_date, end_date)
                # 5250.00 / 15000.25 = 35.00% > 30.00% target
                base["food_cost"] = Decimal("5250.00")
                return base

            def get_weekly_revenue(self, start_date: str, end_date: str) -> list[dict]:
                return [
                    {"day": "Mon", "rooms": Decimal("10000.00"), "restaurant": Decimal("2500.00")},
                    {"day": "Tue", "rooms": Decimal("11000.00"), "restaurant": Decimal("2700.50")},
                    {"day": "Wed", "rooms": Decimal("9500.25"), "restaurant": Decimal("3100.00")},
                    {"day": "Thu", "rooms": Decimal("12000.00"), "restaurant": Decimal("3300.00")},
                    {"day": "Fri", "rooms": Decimal("15000.00"), "restaurant": Decimal("4500.00")},
                    {"day": "Sat", "rooms": Decimal("18000.00"), "restaurant": Decimal("5200.00")},
                    {"day": "Sun", "rooms": Decimal("14000.00"), "restaurant": Decimal("4000.00")},
                ]

        kpis = get_executive_kpis(
            "2026-12-14",
            "2026-12-20",
            user_roles=("Owner",),
            data_source=WeeklyStubSource(),
        )

        series = kpis["weekly_revenue_series"]
        self.assertEqual([d["day"] for d in series], ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
        self.assertEqual(series[0]["rooms"], Decimal("10000.00"))
        self.assertEqual(series[0]["restaurant"], Decimal("2500.00"))
        self.assertEqual(series[0]["total"], Decimal("12500.00"))
        self.assertEqual(series[5]["total"], Decimal("23200.00"))

        self.assertEqual(kpis["restaurant"]["food_cost_target_pct"], Decimal("30.00"))
        self.assertEqual(kpis["restaurant"]["food_cost_pct"], Decimal("35.00"))
        self.assertTrue(kpis["restaurant"]["food_cost_alert"])
        self.assertTrue(any("Food cost" in msg for msg in kpis["alerts"]))

    def test_food_cost_within_target_has_no_alert(self) -> None:
        class HealthyFoodCostSource(StubReadOnlyDataSource):
            def get_restaurant_summary(self, start_date: str, end_date: str) -> dict:
                base = super().get_restaurant_summary(start_date, end_date)
                # 4200.00 / 15000.25 = 28.00% <= 30.00% target
                base["food_cost"] = Decimal("4200.00")
                return base

        kpis = get_executive_kpis(
            "2026-12-16",
            user_roles=("Owner",),
            data_source=HealthyFoodCostSource(),
        )
        self.assertEqual(kpis["restaurant"]["food_cost_pct"], Decimal("28.00"))
        self.assertFalse(kpis["restaurant"]["food_cost_alert"])
        self.assertEqual(kpis["alerts"], [])


if __name__ == "__main__":
    unittest.main()
