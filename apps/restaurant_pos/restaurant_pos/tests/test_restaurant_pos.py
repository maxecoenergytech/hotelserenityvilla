from __future__ import annotations

import sys
import unittest
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

# Ensure apps/restaurant_pos is importable when running unittest from repo root
_APP_ROOT = Path(__file__).resolve().parents[2]
if str(_APP_ROOT) not in sys.path:
    sys.path.insert(0, str(_APP_ROOT))

from restaurant_pos.integrations.hotel_sync import (  # noqa: E402
    HotelSyncService,
    RoomNotInHouseError,
    compute_payload_hash,
)
from restaurant_pos.restaurant_pos.doctype.restaurant_outlet.restaurant_outlet import (  # noqa: E402
    RestaurantOutlet,
)
from restaurant_pos.restaurant_pos.doctype.restaurant_table.restaurant_table import (  # noqa: E402
    RestaurantTable,
)
from restaurant_pos.services.kot_service import KOTService  # noqa: E402
from restaurant_pos.services.pos_service import POSService  # noqa: E402


class FakeHotelPmsClient:
    """In-memory mock of hotel_pms.public_api for standalone unit tests."""

    def __init__(
        self,
        inhouse_rooms: list[dict[str, str]] | None = None,
        *,
        fail_post_times: int = 0,
        duplicate_on_post: bool = False,
    ) -> None:
        self.inhouse_rooms = (
            inhouse_rooms
            if inhouse_rooms is not None
            else [
                {"room_number": "101", "guest_display_name": "A. Sharma"},
                {"room_number": "204", "guest_display_name": "R. Patel"},
            ]
        )
        self.fail_post_times = fail_post_times
        self.duplicate_on_post = duplicate_on_post
        self.posted_charges: list[dict[str, Any]] = []
        self.status_updates: list[dict[str, Any]] = []
        self._post_attempts = 0
        self._seen_keys: dict[str, str] = {}

    def get_inhouse_rooms(self) -> list[dict[str, str]]:
        return list(self.inhouse_rooms)

    def post_room_charge(self, payload: dict[str, Any]) -> dict[str, Any]:
        self._post_attempts += 1
        if self._post_attempts <= self.fail_post_times:
            raise ConnectionError("hotel_pms temporarily unavailable")

        key = payload["idempotency_key"]
        if self.duplicate_on_post or key in self._seen_keys:
            fc_id = self._seen_keys.get(key, "FC-2026-00001")
            self._seen_keys[key] = fc_id
            return {"status": "duplicate", "folio_charge_id": fc_id}

        fc_id = f"FC-2026-{len(self.posted_charges) + 1:05d}"
        self._seen_keys[key] = fc_id
        self.posted_charges.append(payload)
        return {"status": "created", "folio_charge_id": fc_id}

    def update_room_charge_status(
        self, idempotency_key: str, status: str, version: int = 1
    ) -> dict[str, Any]:
        self.status_updates.append(
            {
                "idempotency_key": idempotency_key,
                "status": status,
                "version": version,
            }
        )
        fc_id = self._seen_keys.get(idempotency_key, "FC-2026-00001")
        result_status = "voided" if status == "Void" else "updated"
        return {"status": result_status, "folio_charge_id": fc_id}


class TestRestaurantPOS(unittest.TestCase):
    def _make_pos(
        self,
        *,
        client: FakeHotelPmsClient | None = None,
        max_retries: int = 3,
        tax_rate: str = "5.0",
    ) -> tuple[POSService, FakeHotelPmsClient]:
        fake_client = client or FakeHotelPmsClient()
        sync_service = HotelSyncService(
            client=fake_client,
            max_retries=max_retries,
            base_backoff_seconds=2.0,
        )
        outlet = RestaurantOutlet(
            name="Main Dining",
            outlet_name="Main Dining",
            cost_center="Restaurant - CC",
            kitchen_warehouse="Main Kitchen - WH",
            tax_rate=tax_rate,
            is_active=1,
        )
        tables = {
            "T1": RestaurantTable(
                name="T1", table_number="T1", outlet="Main Dining", capacity=4, status="Available"
            ),
            "T2": RestaurantTable(
                name="T2", table_number="T2", outlet="Main Dining", capacity=4, status="Available"
            ),
            "T3": RestaurantTable(
                name="T3", table_number="T3", outlet="Main Dining", capacity=2, status="Available"
            ),
        }
        pos = POSService(
            outlets={"Main Dining": outlet},
            tables=tables,
            kot_service=KOTService(),
            hotel_sync=sync_service,
        )
        return pos, fake_client

    def test_dine_in_order_creation_and_decimal_totals(self) -> None:
        pos, _ = self._make_pos(tax_rate="5.0")
        order = pos.create_order(
            outlet="Main Dining",
            order_type="Dine-in",
            table="T1",
            items=[
                {
                    "item_code": "ITEM-01",
                    "item_name": "Masala Dosa",
                    "qty": 3,
                    "rate": "33.33",
                    "kitchen_station": "South Indian",
                    "bom": "BOM-DOSA-01",
                },
                {
                    "item_code": "ITEM-02",
                    "item_name": "Filter Coffee",
                    "qty": 2,
                    "rate": "0.10",
                    "kitchen_station": "Beverage Bar",
                },
                {
                    "item_code": "ITEM-03",
                    "item_name": "Vada",
                    "qty": 1,
                    "rate": "0.20",
                    "kitchen_station": "South Indian",
                },
            ],
        )

        # 3 * 33.33 = 99.99; 2 * 0.10 = 0.20; 1 * 0.20 = 0.20 -> net = 100.39
        # 5% of 100.39 = 5.0195 -> 5.02; grand = 105.41
        self.assertEqual(Decimal(str(order.net_total)), Decimal("100.39"))
        self.assertEqual(Decimal(str(order.tax_total)), Decimal("5.02"))
        self.assertEqual(Decimal(str(order.grand_total)), Decimal("105.41"))
        self.assertEqual(order.hotel_sync_status, "Not Applicable")
        self.assertEqual(pos.tables["T1"].status, "Occupied")
        self.assertEqual(pos.tables["T1"].current_order, order.name)

        kots = pos.kot_service.get_kots_for_order(order.name)
        self.assertEqual(len(kots), 2)
        stations = {k.kitchen_station for k in kots}
        self.assertEqual(stations, {"South Indian", "Beverage Bar"})

    def test_takeaway_order_creation(self) -> None:
        pos, _ = self._make_pos(tax_rate="18.0")
        order = pos.create_order(
            outlet="Main Dining",
            order_type="Takeaway",
            payment_mode="UPI",
            items=[{"item_code": "PASTA-01", "item_name": "Penne", "qty": 2, "rate": "250.00"}],
        )
        self.assertEqual(order.order_type, "Takeaway")
        self.assertEqual(order.net_total, 500.0)
        self.assertEqual(order.tax_total, 90.0)
        self.assertEqual(order.grand_total, 590.0)
        self.assertEqual(order.hotel_sync_status, "Not Applicable")
        self.assertEqual(len(pos.kot_service.get_kots_for_order(order.name)), 1)

    def test_kot_status_update_syncs_order_items(self) -> None:
        pos, _ = self._make_pos()
        order = pos.create_order(
            outlet="Main Dining",
            order_type="Dine-in",
            table="T1",
            items=[
                {
                    "item_code": "GRILL-01",
                    "item_name": "Paneer Tikka",
                    "qty": 1,
                    "rate": "320.00",
                    "kitchen_station": "Tandoor",
                }
            ],
        )
        kot = pos.kot_service.get_kots_for_order(order.name)[0]
        pos.kot_service.update_kot_status(kot.name, "Preparing", order=order)
        self.assertEqual(kot.status, "Preparing")
        self.assertEqual(order.items[0].kitchen_status, "Preparing")

    def test_table_transfer_and_occupied_guard(self) -> None:
        pos, _ = self._make_pos()
        order1 = pos.create_order(
            outlet="Main Dining",
            order_type="Dine-in",
            table="T1",
            items=[{"item_code": "A", "item_name": "Item A", "qty": 1, "rate": "100.00"}],
        )
        pos.create_order(
            outlet="Main Dining",
            order_type="Dine-in",
            table="T3",
            items=[{"item_code": "B", "item_name": "Item B", "qty": 1, "rate": "50.00"}],
        )

        with self.assertRaises(ValueError):
            pos.transfer_table(order1.name, "T3")

        pos.transfer_table(order1.name, "T2")
        self.assertEqual(order1.table, "T2")
        self.assertEqual(pos.tables["T1"].status, "Available")
        self.assertIsNone(pos.tables["T1"].current_order)
        self.assertEqual(pos.tables["T2"].status, "Occupied")
        self.assertEqual(pos.tables["T2"].current_order, order1.name)
        for kot in pos.kot_service.get_kots_for_order(order1.name):
            self.assertEqual(kot.table_number, "T2")

    def test_table_merge(self) -> None:
        pos, _ = self._make_pos(tax_rate="5.0")
        target = pos.create_order(
            outlet="Main Dining",
            order_type="Dine-in",
            table="T1",
            items=[{"item_code": "A", "item_name": "Item A", "qty": 1, "rate": "100.00"}],
        )
        source = pos.create_order(
            outlet="Main Dining",
            order_type="Dine-in",
            table="T2",
            items=[{"item_code": "B", "item_name": "Item B", "qty": 2, "rate": "50.00"}],
        )

        merged = pos.merge_tables(source.name, target.name)
        self.assertEqual(merged.net_total, 200.0)
        self.assertEqual(merged.tax_total, 10.0)
        self.assertEqual(merged.grand_total, 210.0)
        self.assertEqual(source.status, "Void")
        self.assertEqual(pos.tables["T2"].status, "Available")

    def test_bill_split(self) -> None:
        pos, _ = self._make_pos(tax_rate="5.0")
        order = pos.create_order(
            outlet="Main Dining",
            order_type="Dine-in",
            table="T1",
            items=[
                {"item_code": "A", "item_name": "Item A", "qty": 3, "rate": "100.00"},
                {"item_code": "B", "item_name": "Item B", "qty": 1, "rate": "50.00"},
            ],
        )

        orig, split_order = pos.split_bill(order.name, [{"item_code": "A", "qty": 1}])
        self.assertEqual(split_order.split_from_order, orig.name)
        # Original: 2 * 100 + 50 = 250 net, 12.50 tax, 262.50 grand
        self.assertEqual(orig.net_total, 250.0)
        self.assertEqual(orig.tax_total, 12.5)
        self.assertEqual(orig.grand_total, 262.5)
        # Split: 1 * 100 = 100 net, 5.00 tax, 105.00 grand
        self.assertEqual(split_order.net_total, 100.0)
        self.assertEqual(split_order.tax_total, 5.0)
        self.assertEqual(split_order.grand_total, 105.0)

    def test_room_order_non_blocking_enqueue_and_successful_sync(self) -> None:
        pos, client = self._make_pos(tax_rate="5.0")
        order = pos.create_order(
            outlet="Main Dining",
            order_type="Room",
            room_number="101",
            items=[{"item_code": "CLUB-01", "item_name": "Club Sandwich", "qty": 1, "rate": "400.00"}],
            sync_immediately=False,
        )

        # Saved locally first without blocking POS
        self.assertEqual(order.hotel_sync_status, "Pending")
        self.assertEqual(order.guest_name, "A. Sharma")
        self.assertEqual(order.idempotency_key, f"POS-{order.name}")
        self.assertEqual(len(client.posted_charges), 0)
        self.assertEqual(len(pos.hotel_sync.logs), 1)
        self.assertEqual(pos.hotel_sync.logs[0].status, "Pending")

        # Background outbox processes the queued sync
        processed = pos.hotel_sync.process_pending_outbox()
        self.assertEqual(processed, 1)
        self.assertEqual(order.hotel_sync_status, "Synced")
        self.assertEqual(order.folio_charge_id, "FC-2026-00001")
        self.assertEqual(len(client.posted_charges), 1)

        log = pos.hotel_sync.logs[0]
        self.assertEqual(log.status, "Success")
        self.assertEqual(log.payload_hash, compute_payload_hash(client.posted_charges[0]))

    def test_room_order_duplicate_idempotency_handling(self) -> None:
        client = FakeHotelPmsClient(duplicate_on_post=True)
        pos, _ = self._make_pos(client=client)
        order = pos.create_order(
            outlet="Main Dining",
            order_type="Room",
            room_number="101",
            items=[{"item_code": "TEA-01", "item_name": "Masala Chai", "qty": 2, "rate": "80.00"}],
            sync_immediately=True,
        )
        self.assertEqual(order.hotel_sync_status, "Synced")
        self.assertEqual(order.folio_charge_id, "FC-2026-00001")
        self.assertEqual(pos.hotel_sync.logs[0].status, "Success")

    def test_room_order_rejected_when_room_not_in_house(self) -> None:
        pos, client = self._make_pos()
        with self.assertRaises(RoomNotInHouseError):
            pos.create_order(
                outlet="Main Dining",
                order_type="Room",
                room_number="999",
                items=[{"item_code": "TEA-01", "item_name": "Masala Chai", "qty": 1, "rate": "80.00"}],
            )
        self.assertEqual(len(pos.orders), 0)
        self.assertEqual(len(client.posted_charges), 0)

    def test_room_order_retry_backoff_and_failure_log(self) -> None:
        client = FakeHotelPmsClient(fail_post_times=5)
        pos, _ = self._make_pos(client=client, max_retries=3)
        order = pos.create_order(
            outlet="Main Dining",
            order_type="Room",
            room_number="204",
            items=[{"item_code": "SOUP-01", "item_name": "Tomato Soup", "qty": 1, "rate": "150.00"}],
            sync_immediately=False,
        )

        log = pos.hotel_sync.logs[0]
        t0 = datetime(2026, 12, 16, 12, 0, 0, tzinfo=UTC)

        # Attempt 1 -> Retrying, backoff 2s
        pos.hotel_sync.process_pending_outbox(now=t0)
        self.assertEqual(log.status, "Retrying")
        self.assertEqual(log.retry_count, 1)
        self.assertEqual(log.next_retry_at, t0 + timedelta(seconds=2))
        self.assertIn("temporarily unavailable", log.error)

        # Too early -> skipped
        self.assertEqual(pos.hotel_sync.process_pending_outbox(now=t0 + timedelta(seconds=1)), 0)

        # Attempt 2 -> Retrying, backoff 4s
        t1 = t0 + timedelta(seconds=2)
        pos.hotel_sync.process_pending_outbox(now=t1)
        self.assertEqual(log.status, "Retrying")
        self.assertEqual(log.retry_count, 2)
        self.assertEqual(log.next_retry_at, t1 + timedelta(seconds=4))

        # Attempt 3 -> Max retries reached -> Failed
        t2 = t1 + timedelta(seconds=4)
        pos.hotel_sync.process_pending_outbox(now=t2)
        self.assertEqual(log.status, "Failed")
        self.assertEqual(log.retry_count, 3)
        self.assertEqual(order.hotel_sync_status, "Failed")

    def test_room_order_void_sync_uses_same_key_and_increments_version(self) -> None:
        pos, client = self._make_pos()
        order = pos.create_order(
            outlet="Main Dining",
            order_type="Room",
            room_number="101",
            items=[{"item_code": "BIRYANI-01", "item_name": "Veg Biryani", "qty": 1, "rate": "350.00"}],
            sync_immediately=True,
        )
        self.assertEqual(order.hotel_sync_status, "Synced")
        self.assertEqual(order.sync_version, 1)
        original_key = order.idempotency_key

        pos.void_order(order.name, reason="Guest cancelled", sync_immediately=True)
        self.assertEqual(order.status, "Void")
        self.assertEqual(order.hotel_sync_status, "Voided")
        self.assertEqual(order.sync_version, 2)
        self.assertEqual(len(client.status_updates), 1)
        self.assertEqual(
            client.status_updates[0],
            {"idempotency_key": original_key, "status": "Void", "version": 2},
        )


if __name__ == "__main__":
    unittest.main()
