from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from decimal import Decimal
from typing import Any

from executive_view.services.dashboard_service import (
    EXECUTIVE_DASHBOARD_ROLES,
    HOTEL_ROLES,
    RESTAURANT_ROLES,
    ReadOnlyDataSource,
    _DefaultEmptyDataSource,
    _to_iso_date,
    get_executive_kpis,
    quantize_money,
)


def _build_restaurant_activity(restaurant: dict[str, Any]) -> dict[str, Any]:
    bills_by_type = dict(restaurant.get("bills_by_type", {}))
    return {
        "bills_total": int(restaurant.get("bills_total", 0)),
        "bills_by_type": {
            "Dine-in": int(bills_by_type.get("Dine-in", 0)),
            "Takeaway": int(bills_by_type.get("Takeaway", 0)),
            "Room": int(bills_by_type.get("Room", 0)),
        },
        "in_house_orders_count": int(restaurant.get("in_house_orders_count", 0)),
        "items_cooking_count": int(restaurant.get("items_cooking_count", 0)),
        "items_served_count": int(restaurant.get("items_served_count", 0)),
        "sales_total": quantize_money(restaurant.get("restaurant_revenue", 0)),
    }


def _build_hotel_activity(hotel: dict[str, Any]) -> dict[str, Any]:
    total_rooms = int(hotel.get("total_rooms", 0))
    occupied_rooms = int(hotel.get("occupied_rooms", 0))
    occupancy_pct = (
        quantize_money((Decimal(occupied_rooms) / Decimal(total_rooms)) * Decimal("100"))
        if total_rooms > 0
        else quantize_money(0)
    )
    room_orders = [
        {
            "room_number": order.get("room_number", ""),
            "guest_name": order.get("guest_name", ""),
            "order_count": int(order.get("order_count", 0)),
            "amount": quantize_money(order.get("amount", 0)),
            "read_only": True,
        }
        for order in hotel.get("room_orders", [])
    ]
    room_orders_total = quantize_money(
        sum((o["amount"] for o in room_orders), quantize_money(0))
    )
    return {
        "arrivals": int(hotel.get("arrivals", 0)),
        "departures": int(hotel.get("departures", 0)),
        "in_house_guests": int(hotel.get("in_house_guests", 0)),
        "occupancy_pct": occupancy_pct,
        "room_orders": room_orders,
        "room_orders_total_amount": room_orders_total,
    }


def get_daily_activity_report(
    report_date: str | date,
    *,
    team: str,
    user_roles: Iterable[str],
    data_source: ReadOnlyDataSource | None = None,
) -> dict[str, Any]:
    """Return the read-only daily activity report for Hotel, Restaurant, or Owner side-by-side."""
    roles = set(user_roles)
    date_iso = _to_iso_date(report_date)
    source = data_source or _DefaultEmptyDataSource()

    if team == "restaurant":
        if not (roles & (RESTAURANT_ROLES | EXECUTIVE_DASHBOARD_ROLES)):
            raise PermissionError("User lacks permission to view Restaurant daily activity.")
        restaurant = source.get_restaurant_summary(date_iso, date_iso)
        return {
            "report_date": date_iso,
            "team": "restaurant",
            "restaurant": _build_restaurant_activity(restaurant),
        }

    if team == "hotel":
        if not (roles & (HOTEL_ROLES | EXECUTIVE_DASHBOARD_ROLES)):
            raise PermissionError("User lacks permission to view Hotel daily activity.")
        hotel = source.get_hotel_summary(date_iso, date_iso)
        return {
            "report_date": date_iso,
            "team": "hotel",
            "hotel": _build_hotel_activity(hotel),
        }

    if team == "owner":
        if not (roles & EXECUTIVE_DASHBOARD_ROLES):
            raise PermissionError("Side-by-side Owner report is restricted to Owner/Executive.")
        hotel = source.get_hotel_summary(date_iso, date_iso)
        restaurant = source.get_restaurant_summary(date_iso, date_iso)
        kpis = get_executive_kpis(
            date_iso,
            date_iso,
            user_roles=roles,
            data_source=source,
        )
        return {
            "report_date": date_iso,
            "team": "owner",
            "hotel": _build_hotel_activity(hotel),
            "restaurant": _build_restaurant_activity(restaurant),
            "combined_revenue": kpis["revenue"],
            "staff_by_profit_centre": kpis["staff_by_profit_centre"],
            "accounts_position": {
                "money_received": kpis["accounts"]["money_received"],
                "outstanding_folios": kpis["hotel"]["outstanding_folios"],
                "payables": kpis["accounts"]["payables"],
                "gst_summary": kpis["accounts"]["gst_summary"],
            },
        }

    raise ValueError(f"Unsupported report team: {team}")
