from __future__ import annotations

import json
import unittest
from pathlib import Path

PAGE_DIR = (
    Path(__file__).resolve().parents[1]
    / "hotel_pms"
    / "page"
    / "tape_chart"
)


class TestTapeChartPage(unittest.TestCase):
    def test_tape_chart_files_exist(self) -> None:
        for filename in (
            "tape_chart.json",
            "tape_chart.html",
            "tape_chart.css",
            "tape_chart.js",
        ):
            self.assertTrue((PAGE_DIR / filename).is_file(), f"Missing {filename}")

    def test_tape_chart_json_valid_and_hotel_roles_only(self) -> None:
        raw = (PAGE_DIR / "tape_chart.json").read_text(encoding="utf-8")
        data = json.loads(raw)

        self.assertEqual(data.get("doctype"), "Page")
        self.assertEqual(data.get("module"), "Hotel PMS")
        self.assertEqual(data.get("page_name"), "tape-chart")

        roles = [entry.get("role") for entry in data.get("roles", [])]
        expected_roles = {"Front Desk", "Hotel Manager", "System Manager"}
        self.assertEqual(set(roles), expected_roles)
        self.assertEqual(len(roles), len(expected_roles))

    def test_tape_chart_assets_contain_required_hooks_and_styles(self) -> None:
        html = (PAGE_DIR / "tape_chart.html").read_text(encoding="utf-8")
        css = (PAGE_DIR / "tape_chart.css").read_text(encoding="utf-8")
        js = (PAGE_DIR / "tape_chart.js").read_text(encoding="utf-8")

        self.assertIn("tape-chart-shell", html)
        self.assertIn("#1B4332", css)
        for status_class in (
            "tc-status-available",
            "tc-status-occupied",
            "tc-status-dirty",
            "tc-status-cleaning",
            "tc-status-out-of-order",
        ):
            self.assertIn(status_class, css)
        self.assertIn("tc-source-badge", css)
        self.assertIn("prefers-color-scheme: dark", css)

        self.assertIn("frappe.pages['tape-chart'].on_page_load", js)
        self.assertIn("frappe.call", js)
        self.assertIn("getSamplePreviewData", js)
