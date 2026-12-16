from __future__ import annotations

import json
import unittest
from pathlib import Path

PAGE_DIR = (
    Path(__file__).resolve().parents[1]
    / "executive_view"
    / "page"
    / "executive_dashboard"
)
ADMIN_DESK_PAGE_DIR = (
    Path(__file__).resolve().parents[1]
    / "executive_view"
    / "page"
    / "admin_desk"
)


class TestExecutiveDashboardPage(unittest.TestCase):
    """Verify the Executive Dashboard Frappe Page files, metadata, and role restrictions."""

    def test_page_files_exist(self) -> None:
        expected_files = (
            "executive_dashboard.json",
            "executive_dashboard.html",
            "executive_dashboard.css",
            "executive_dashboard.js",
        )
        for filename in expected_files:
            path = PAGE_DIR / filename
            self.assertTrue(path.is_file(), f"Missing expected page file: {path}")
            self.assertGreater(path.stat().st_size, 0, f"Page file is empty: {path}")

    def test_page_json_metadata_and_roles(self) -> None:
        json_path = PAGE_DIR / "executive_dashboard.json"
        data = json.loads(json_path.read_text(encoding="utf-8"))

        self.assertEqual(data.get("doctype"), "Page")
        self.assertEqual(data.get("module"), "Executive View")
        self.assertEqual(data.get("page_name"), "executive-dashboard")
        self.assertEqual(data.get("standard"), "Yes")

        roles = [entry.get("role") for entry in data.get("roles", [])]
        self.assertEqual(
            set(roles),
            {"Owner", "Executive", "System Manager"},
            "Executive Dashboard must be restricted to Owner, Executive, and System Manager.",
        )
        self.assertEqual(len(roles), 3)

    def test_page_assets_have_required_hooks_and_styling(self) -> None:
        css_text = (PAGE_DIR / "executive_dashboard.css").read_text(encoding="utf-8")
        self.assertIn("#1B4332", css_text)

        js_text = (PAGE_DIR / "executive_dashboard.js").read_text(encoding="utf-8")
        self.assertIn("frappe.pages[\"executive-dashboard\"].on_page_load", js_text)
        self.assertIn("frappe.set_route", js_text)

        html_text = (PAGE_DIR / "executive_dashboard.html").read_text(encoding="utf-8")
        self.assertIn("READ-ONLY", html_text)
        self.assertIn("exec-start-date", html_text)
        self.assertIn("exec-end-date", html_text)
        self.assertIn("exec-weekly-revenue-chart", html_text)
        self.assertIn("kpi-food-cost-pct", html_text)
        self.assertIn("kpi-food-cost-alert", html_text)
        self.assertIn("exec-stacked-chart", css_text)
        self.assertIn("renderWeeklyRevenueChart", js_text)


class TestAdminDeskPage(unittest.TestCase):
    """Verify the Administrative Desk Frappe Page files, metadata, and role restrictions."""

    def test_admin_desk_files_exist(self) -> None:
        expected_files = (
            "admin_desk.json",
            "admin_desk.html",
            "admin_desk.css",
            "admin_desk.js",
        )
        for filename in expected_files:
            path = ADMIN_DESK_PAGE_DIR / filename
            self.assertTrue(path.is_file(), f"Missing expected page file: {path}")
            self.assertGreater(path.stat().st_size, 0, f"Page file is empty: {path}")

    def test_admin_desk_json_metadata_and_roles(self) -> None:
        json_path = ADMIN_DESK_PAGE_DIR / "admin_desk.json"
        data = json.loads(json_path.read_text(encoding="utf-8"))

        self.assertEqual(data.get("doctype"), "Page")
        self.assertEqual(data.get("module"), "Executive View")
        self.assertEqual(data.get("page_name"), "admin-desk")
        self.assertEqual(data.get("standard"), "Yes")

        roles = [entry.get("role") for entry in data.get("roles", [])]
        self.assertEqual(
            set(roles),
            {"Hotel Manager", "Restaurant Manager", "HR Manager", "Owner", "System Manager"},
        )
        self.assertEqual(len(roles), 5)

    def test_admin_desk_assets_have_required_hooks(self) -> None:
        css_text = (ADMIN_DESK_PAGE_DIR / "admin_desk.css").read_text(encoding="utf-8")
        self.assertIn("#1B4332", css_text)

        js_text = (ADMIN_DESK_PAGE_DIR / "admin_desk.js").read_text(encoding="utf-8")
        self.assertIn('frappe.pages["admin-desk"].on_page_load', js_text)
        self.assertIn("approve_pending_request", js_text)
        self.assertIn("frappe.set_route", js_text)

        html_text = (ADMIN_DESK_PAGE_DIR / "admin_desk.html").read_text(encoding="utf-8")
        for label in (
            "Arrivals today",
            "Departures today",
            "Open restaurant orders",
            "Rooms out of order",
            "Waiting for approval",
            "Alerts",
            "Users and roles",
            "Rates and menu",
            "Reports",
        ):
            self.assertIn(label, html_text)
