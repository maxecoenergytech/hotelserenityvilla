from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from restaurant_pos.integrations.hotel_sync import HotelSyncService
from restaurant_pos.restaurant_pos.doctype.order_item.order_item import OrderItem
from restaurant_pos.restaurant_pos.doctype.restaurant_outlet.restaurant_outlet import (
    RestaurantOutlet,
)
from restaurant_pos.restaurant_pos.doctype.restaurant_table.restaurant_table import (
    RestaurantTable,
)
from restaurant_pos.restaurant_pos.doctype.table_order.table_order import TableOrder
from restaurant_pos.services.kot_service import KOTService

TWO_PLACES = Decimal("0.01")


def to_decimal(value: Decimal | int | float | str) -> Decimal:
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def round_currency(value: Decimal) -> Decimal:
    return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def calculate_order_totals(
    items: list[OrderItem], tax_rate: Decimal | int | float | str
) -> tuple[Decimal, Decimal, Decimal]:
    net = Decimal("0.00")
    for item in items:
        if getattr(item, "kitchen_status", "New") == "Void":
            continue
        qty = to_decimal(getattr(item, "qty", 0))
        rate = to_decimal(getattr(item, "rate", 0))
        line_amount = round_currency(qty * rate)
        item.amount = float(line_amount)
        net += line_amount

    rate_dec = to_decimal(tax_rate)
    tax = round_currency(net * rate_dec / Decimal("100"))
    grand = round_currency(net + tax)
    return net, tax, grand


class POSService:
    """Core Restaurant POS service for order creation, Decimal billing, table ops, and sync."""

    def __init__(
        self,
        *,
        outlets: dict[str, RestaurantOutlet] | None = None,
        tables: dict[str, RestaurantTable] | None = None,
        orders: dict[str, TableOrder] | None = None,
        kot_service: KOTService | None = None,
        hotel_sync: HotelSyncService | None = None,
    ) -> None:
        self.outlets: dict[str, RestaurantOutlet] = outlets if outlets is not None else {}
        self.tables: dict[str, RestaurantTable] = tables if tables is not None else {}
        self.orders: dict[str, TableOrder] = orders if orders is not None else {}
        self.kot_service: KOTService = kot_service or KOTService()
        self.hotel_sync: HotelSyncService = hotel_sync or HotelSyncService()
        self._order_counter = 0

    def _next_order_name(self) -> str:
        self._order_counter += 1
        return f"ORD-2026-{self._order_counter:05d}"

    def _get_outlet_tax_rate(self, outlet_name: str) -> Decimal:
        outlet = self.outlets.get(outlet_name)
        if outlet is None:
            return Decimal("5.0")
        return to_decimal(getattr(outlet, "tax_rate", "5.0") or "5.0")

    @staticmethod
    def _build_order_items(raw_items: list[dict[str, Any] | OrderItem]) -> list[OrderItem]:
        built: list[OrderItem] = []
        for raw in raw_items:
            if isinstance(raw, OrderItem):
                item = raw
            else:
                item = OrderItem(
                    item_code=raw["item_code"],
                    item_name=raw.get("item_name", raw["item_code"]),
                    bom=raw.get("bom"),
                    qty=raw.get("qty", 1),
                    rate=raw["rate"],
                    modifiers=raw.get("modifiers", ""),
                    kitchen_station=raw.get("kitchen_station"),
                    kitchen_status=raw.get("kitchen_status", "New"),
                    notes=raw.get("notes", ""),
                )
            item.validate()
            built.append(item)
        return built

    def _recalculate(self, order: TableOrder) -> None:
        tax_rate = self._get_outlet_tax_rate(order.outlet)
        net, tax, grand = calculate_order_totals(order.items, tax_rate)
        order.net_total = float(net)
        order.tax_total = float(tax)
        order.grand_total = float(grand)

    def create_order(
        self,
        *,
        outlet: str,
        order_type: str,
        items: list[dict[str, Any] | OrderItem],
        table: str | None = None,
        room_number: str | None = None,
        payment_mode: str | None = None,
        notes: str = "",
        sync_immediately: bool = False,
    ) -> TableOrder:
        if not items:
            raise ValueError("Order must contain at least one item.")

        table_doc: RestaurantTable | None = None
        if order_type == "Dine-in":
            if not table:
                raise ValueError("Table is required for Dine-in orders.")
            table_doc = self.tables.get(table)
            if table_doc is not None and table_doc.status != "Available":
                raise ValueError(f"Table {table} is not available (status: {table_doc.status}).")

        guest_name = ""
        if order_type == "Room":
            guest_name = self.hotel_sync.validate_room_inhouse(room_number or "")
            payment_mode = payment_mode or "Room Charge"

        order_name = self._next_order_name()
        order_items = self._build_order_items(items)
        idempotency_key = f"POS-{order_name}" if order_type == "Room" else None

        order = TableOrder(
            name=order_name,
            outlet=outlet,
            order_type=order_type,
            table=table,
            room_number=room_number,
            guest_name=guest_name,
            status="Placed",
            payment_mode=payment_mode or "",
            order_time=datetime.now(UTC),
            items=order_items,
            hotel_sync_status="Pending" if order_type == "Room" else "Not Applicable",
            idempotency_key=idempotency_key,
            sync_version=1,
            folio_charge_id=None,
            split_from_order=None,
            notes=notes,
        )
        order.validate()
        self._recalculate(order)

        # Save Table Order first (non-blocking POS flow)
        self.orders[order_name] = order

        if table_doc is not None:
            table_doc.status = "Occupied"
            table_doc.current_order = order_name

        # Generate KOTs grouped by kitchen station
        self.kot_service.create_kots_for_order(order)

        # Enqueue one-way room charge sync after saving Table Order
        if order_type == "Room":
            self.hotel_sync.enqueue_room_charge(order, immediate=sync_immediately)

        return order

    def transfer_table(self, order_name: str, target_table_name: str) -> TableOrder:
        order = self.orders.get(order_name)
        if order is None:
            raise KeyError(f"Order not found: {order_name}")
        if order.order_type != "Dine-in":
            raise ValueError("Only Dine-in orders can be transferred between tables.")
        if order.status in ("Paid", "Void"):
            raise ValueError(f"Cannot transfer order in status {order.status}.")

        target_table = self.tables.get(target_table_name)
        if target_table is None:
            raise KeyError(f"Target table not found: {target_table_name}")
        if target_table.status != "Available":
            raise ValueError(
                f"Target table {target_table_name} is not available (status: {target_table.status})."
            )

        old_table_name = order.table
        if old_table_name and old_table_name in self.tables:
            old_table = self.tables[old_table_name]
            old_table.status = "Available"
            old_table.current_order = None

        order.table = target_table_name
        target_table.status = "Occupied"
        target_table.current_order = order_name
        self.kot_service.update_table_for_order(order_name, target_table_name)
        return order

    def merge_tables(self, source_order_name: str, target_order_name: str) -> TableOrder:
        if source_order_name == target_order_name:
            raise ValueError("Cannot merge an order into itself.")
        source = self.orders.get(source_order_name)
        target = self.orders.get(target_order_name)
        if source is None or target is None:
            raise KeyError("Source or target order not found.")
        if source.order_type != "Dine-in" or target.order_type != "Dine-in":
            raise ValueError("Only Dine-in orders can be merged.")
        if source.status in ("Paid", "Void") or target.status in ("Paid", "Void"):
            raise ValueError("Cannot merge Paid or Void orders.")

        for item in source.items:
            if item.kitchen_status == "Void":
                continue
            target.items.append(
                OrderItem(
                    item_code=item.item_code,
                    item_name=item.item_name,
                    bom=getattr(item, "bom", None),
                    qty=item.qty,
                    rate=item.rate,
                    modifiers=item.modifiers,
                    kitchen_station=item.kitchen_station,
                    kitchen_status=item.kitchen_status,
                    notes=item.notes,
                )
            )

        self._recalculate(target)

        source.status = "Void"
        for item in source.items:
            item.kitchen_status = "Void"
        self._recalculate(source)

        if source.table and source.table in self.tables:
            src_table = self.tables[source.table]
            src_table.status = "Available"
            src_table.current_order = None

        return target

    def split_bill(
        self,
        order_name: str,
        split_items: list[dict[str, Any]],
    ) -> tuple[TableOrder, TableOrder]:
        """Split specified item quantities from an order into a new child TableOrder."""
        original = self.orders.get(order_name)
        if original is None:
            raise KeyError(f"Order not found: {order_name}")
        if original.status in ("Paid", "Void"):
            raise ValueError(f"Cannot split order in status {original.status}.")
        if not split_items:
            raise ValueError("Must specify at least one item to split.")

        requested_qty_by_code: dict[str, Decimal] = {}
        for entry in split_items:
            code = entry["item_code"]
            qty = to_decimal(entry["qty"])
            if qty <= Decimal("0"):
                raise ValueError("Split quantity must be greater than zero.")
            requested_qty_by_code[code] = requested_qty_by_code.get(code, Decimal("0")) + qty

        new_items: list[OrderItem] = []
        remaining_items: list[OrderItem] = []

        for item in original.items:
            if item.kitchen_status == "Void":
                remaining_items.append(item)
                continue
            req_qty = requested_qty_by_code.get(item.item_code, Decimal("0"))
            item_qty = to_decimal(item.qty)

            if req_qty <= Decimal("0"):
                remaining_items.append(item)
                continue

            move_qty = min(item_qty, req_qty)
            requested_qty_by_code[item.item_code] = req_qty - move_qty

            new_item = OrderItem(
                item_code=item.item_code,
                item_name=item.item_name,
                bom=getattr(item, "bom", None),
                qty=float(move_qty),
                rate=item.rate,
                modifiers=item.modifiers,
                kitchen_station=item.kitchen_station,
                kitchen_status=item.kitchen_status,
                notes=item.notes,
            )
            new_item.validate()
            new_items.append(new_item)

            leftover_qty = item_qty - move_qty
            if leftover_qty > Decimal("0"):
                item.qty = float(leftover_qty)
                item.validate()
                remaining_items.append(item)

        unfulfilled = {k: v for k, v in requested_qty_by_code.items() if v > Decimal("0")}
        if unfulfilled:
            raise ValueError(f"Insufficient item quantity to split: {unfulfilled}")
        if not remaining_items:
            raise ValueError("Cannot split all items out of the original order.")

        original.items = remaining_items
        self._recalculate(original)

        split_name = self._next_order_name()
        split_order = TableOrder(
            name=split_name,
            outlet=original.outlet,
            order_type=original.order_type,
            table=original.table,
            room_number=original.room_number,
            guest_name=original.guest_name,
            status=original.status,
            payment_mode=original.payment_mode,
            order_time=datetime.now(UTC),
            items=new_items,
            hotel_sync_status="Not Applicable",
            idempotency_key=None,
            sync_version=1,
            folio_charge_id=None,
            split_from_order=original.name,
            notes=f"Split from {original.name}",
        )
        self._recalculate(split_order)
        self.orders[split_name] = split_order
        return original, split_order

    def void_order(
        self,
        order_name: str,
        *,
        reason: str = "",
        sync_immediately: bool = True,
    ) -> TableOrder:
        order = self.orders.get(order_name)
        if order is None:
            raise KeyError(f"Order not found: {order_name}")
        if order.status == "Void":
            return order

        order.status = "Void"
        if reason:
            order.notes = f"{order.notes}\nVoid reason: {reason}".strip()

        for item in order.items:
            item.kitchen_status = "Void"

        self.kot_service.void_kots_for_order(order_name)

        if order.order_type == "Dine-in" and order.table and order.table in self.tables:
            table_doc = self.tables[order.table]
            if table_doc.current_order == order_name:
                table_doc.status = "Available"
                table_doc.current_order = None

        if order.order_type == "Room":
            self.hotel_sync.enqueue_status_update(
                order, "Void", immediate=sync_immediately
            )

        return order
