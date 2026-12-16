from __future__ import annotations

import json
import unittest
from pathlib import Path

PAGE_ROOT = (
    Path(__file__).resolve().parents[1]
    / "restaurant_pos"
    / "page"
)


class TestRestaurantPOSPages(unittest.TestCase):
    def _assert_page_files_and_metadata(
        self,
        page_name: str,
        expected_roles: set[str],
    ) -> dict:
        page_dir = PAGE_ROOT / page_name
        self.assertTrue(page_dir.is_dir(), f"Missing page directory: {page_dir}")

        for ext in ("json", "html", "css", "js"):
            file_path = page_dir / f"{page_name}.{ext}"
            self.assertTrue(file_path.is_file(), f"Missing page file: {file_path}")
            self.assertGreater(file_path.stat().st_size, 0, f"Empty file: {file_path}")

        data = json.loads((page_dir / f"{page_name}.json").read_text(encoding="utf-8"))
        self.assertEqual(data.get("doctype"), "Page")
        self.assertEqual(data.get("module"), "Restaurant POS")
        self.assertEqual(data.get("page_name"), page_name)

        roles = {r.get("role") for r in data.get("roles", [])}
        self.assertEqual(roles, expected_roles)
        return data

    def test_restaurant_pos_terminal_page(self) -> None:
        self._assert_page_files_and_metadata(
            "restaurant_pos_terminal",
            {"Waiter", "Restaurant Manager", "System Manager"},
        )
        js_text = (
            PAGE_ROOT / "restaurant_pos_terminal" / "restaurant_pos_terminal.js"
        ).read_text(encoding="utf-8")
        html_text = (
            PAGE_ROOT / "restaurant_pos_terminal" / "restaurant_pos_terminal.html"
        ).read_text(encoding="utf-8")
        css_text = (
            PAGE_ROOT / "restaurant_pos_terminal" / "restaurant_pos_terminal.css"
        ).read_text(encoding="utf-8")

        self.assertIn("hotel_pms.public_api.get_inhouse_rooms", js_text)
        self.assertIn("Dine-in", html_text)
        self.assertIn("Takeaway", html_text)
        self.assertIn("Room Service", html_text)
        self.assertIn("Send KOT", html_text)
        self.assertIn("Charge to room", html_text)
        self.assertIn("Print bill", html_text)
        self.assertIn("Void", html_text)

        self.assertIn("pos-status-pill", html_text)
        self.assertIn("pos-status-pill", css_text)
        self.assertIn("pos-print-bill-btn", js_text)
        self.assertIn("printBill", js_text)

        for status, cls in (
            ("Free", "is-free"),
            ("Cooking", "is-cooking"),
            ("Open", "is-open"),
            ("Ready", "is-ready"),
            ("Bill due", "is-bill-due"),
        ):
            self.assertIn(status, html_text)
            self.assertIn(status, js_text)
            self.assertIn(cls, html_text)
            self.assertIn(cls, css_text)
            self.assertIn(cls, js_text)

    def test_kitchen_display_page(self) -> None:
        self._assert_page_files_and_metadata(
            "kitchen_display",
            {"Kitchen Staff", "Restaurant Manager", "System Manager"},
        )
        js_text = (
            PAGE_ROOT / "kitchen_display" / "kitchen_display.js"
        ).read_text(encoding="utf-8")
        html_text = (
            PAGE_ROOT / "kitchen_display" / "kitchen_display.html"
        ).read_text(encoding="utf-8")

        self.assertIn("frappe.realtime.on", js_text)
        for status in ("New", "Preparing", "Ready", "Served"):
            self.assertIn(status, html_text)
            self.assertIn(status, js_text)


if __name__ == "__main__":
    unittest.main()
