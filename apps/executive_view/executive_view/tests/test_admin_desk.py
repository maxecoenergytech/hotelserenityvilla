from __future__ import annotations

import sys
import unittest
from decimal import Decimal
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[2]
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from executive_view.services.admin_desk_service import (  # noqa: E402
    approve_pending_request,
    get_admin_desk_summary,
)


class StubAdminDeskDataSource:
    def __init__(self) -> None:
        self.approved_calls: list[tuple[str, str, list[str]]] = []

    def get_admin_kpis(self, business_date: str) -> dict:
        return {
            "arrivals_today": 9,
            "departures_today": 5,
            "open_restaurant_orders": 12,
            "rooms_out_of_order": 2,
        }

    def get_pending_approvals(self, business_date: str) -> list[dict]:
        return [
            {
                "request_type": "Discount",
                "request_id": "DISC-001",
                "title": "15% Corporate Discount - Room 204",
                "requested_by": "Front Desk",
                "amount": Decimal("1200.505"),
                "status": "Pending",
            },
            {
                "request_type": "Void order",
                "request_id": "VOID-002",
                "title": "Void KOT #88 (Duplicate)",
                "requested_by": "Waiter",
                "amount": Decimal("450.00"),
                "status": "Pending",
            },
            {
                "request_type": "Leave",
                "request_id": "LVE-003",
                "title": "2 Days Casual Leave - Ramesh",
                "requested_by": "Housekeeping",
                "amount": None,
                "status": "Pending",
            },
        ]

    def get_admin_alerts(self, business_date: str) -> dict:
        return {
            "low_stock": [
                {
                    "item_code": "ING-010",
                    "item_name": "Basmati Rice",
                    "qty": Decimal("4.5"),
                    "reorder_level": Decimal("10"),
                }
            ],
            "absent_staff": [
                {"employee_name": "Suresh Kumar", "department": "Kitchen"},
            ],
            "nightly_backup_status": {
                "status": "OK",
                "last_backup_at": "2026-12-17T02:00:00Z",
                "message": "Nightly backup completed.",
            },
        }

    def approve_request(
        self, request_type: str, request_id: str, *, approved_by_roles: list[str]
    ) -> dict:
        self.approved_calls.append((request_type, request_id, approved_by_roles))
        return {
            "request_type": request_type,
            "request_id": request_id,
            "status": "Approved",
            "amount": Decimal("1200.51"),
            "approved_by_roles": approved_by_roles,
        }


class TestAdminDeskService(unittest.TestCase):
    def setUp(self) -> None:
        self.source = StubAdminDeskDataSource()

    def test_summary_kpis_approvals_and_alerts(self) -> None:
        summary = get_admin_desk_summary(
            "2026-12-17",
            user_roles=("Owner",),
            data_source=self.source,
        )
        self.assertEqual(summary["kpis"]["arrivals_today"], 9)
        self.assertEqual(summary["kpis"]["departures_today"], 5)
        self.assertEqual(summary["kpis"]["open_restaurant_orders"], 12)
        self.assertEqual(summary["kpis"]["rooms_out_of_order"], 2)

        approvals = summary["pending_approvals"]
        self.assertEqual(len(approvals), 3)
        self.assertEqual(approvals[0]["amount"], Decimal("1200.51"))
        self.assertTrue(all(a["can_approve"] for a in approvals))

        alerts = summary["alerts"]
        self.assertEqual(alerts["low_stock"][0]["item_name"], "Basmati Rice")
        self.assertEqual(alerts["low_stock"][0]["qty"], Decimal("4.50"))
        self.assertEqual(alerts["absent_staff"][0]["employee_name"], "Suresh Kumar")
        self.assertEqual(alerts["nightly_backup_status"]["status"], "OK")

    def test_approval_permissions_by_role(self) -> None:
        # Hotel Manager can approve Discount, not Leave
        res = approve_pending_request(
            "Discount", "DISC-001", user_roles=("Hotel Manager",), data_source=self.source
        )
        self.assertEqual(res["status"], "Approved")
        self.assertEqual(res["amount"], Decimal("1200.51"))

        with self.assertRaises(PermissionError):
            approve_pending_request(
                "Leave", "LVE-003", user_roles=("Hotel Manager",), data_source=self.source
            )

        # HR Manager can approve Leave, not Void order
        leave_res = approve_pending_request(
            "leave", "LVE-003", user_roles=("HR Manager",), data_source=self.source
        )
        self.assertEqual(leave_res["request_type"], "Leave")
        self.assertEqual(leave_res["status"], "Approved")

        with self.assertRaises(PermissionError):
            approve_pending_request(
                "Void order", "VOID-002", user_roles=("HR Manager",), data_source=self.source
            )

        # Restaurant Manager can approve Void order
        void_res = approve_pending_request(
            "void_order", "VOID-002", user_roles=("Restaurant Manager",), data_source=self.source
        )
        self.assertEqual(void_res["request_type"], "Void order")
        self.assertEqual(void_res["status"], "Approved")

    def test_unauthorized_roles_blocked(self) -> None:
        for role in ("Waiter", "Front Desk", "Executive"):
            with self.assertRaises(PermissionError):
                get_admin_desk_summary("2026-12-17", user_roles=(role,), data_source=self.source)
            with self.assertRaises(PermissionError):
                approve_pending_request(
                    "Discount", "DISC-001", user_roles=(role,), data_source=self.source
                )

    def test_invalid_request_type_or_id_raises(self) -> None:
        with self.assertRaises(ValueError):
            approve_pending_request("Refund", "REF-1", user_roles=("Owner",), data_source=self.source)
        with self.assertRaises(ValueError):
            approve_pending_request("Discount", "  ", user_roles=("Owner",), data_source=self.source)


if __name__ == "__main__":
    unittest.main()
