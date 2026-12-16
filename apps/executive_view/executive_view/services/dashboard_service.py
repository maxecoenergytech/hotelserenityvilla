from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Protocol

from executive_view.executive_view.doctype.executive_snapshot.executive_snapshot import (
    ExecutiveSnapshot,
    serialize_metrics,
)

MONEY_QUANTUM = Decimal("0.01")
HUNDRED = Decimal("100")
DAYS_OF_WEEK: tuple[str, ...] = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
DEFAULT_FOOD_COST_TARGET_PCT = Decimal("30.00")

# Role definitions aligned with docs/implementation-plan.md Section 6
EXECUTIVE_DASHBOARD_ROLES: frozenset[str] = frozenset({"Owner", "Executive", "System Manager"})
SALARY_ALLOWED_ROLES: frozenset[str] = frozenset({"Owner", "HR Manager"})
HOTEL_ROLES: frozenset[str] = frozenset({"Owner", "Hotel Manager", "Front Desk", "Housekeeping"})
RESTAURANT_ROLES: frozenset[str] = frozenset({"Owner", "Restaurant Manager", "Waiter", "Kitchen"})
ACCOUNTS_ROLES: frozenset[str] = frozenset({"Owner", "Accountant"})
HR_ATTENDANCE_ROLES: frozenset[str] = frozenset({"Owner", "HR Manager", "Department Head"})

DRILLDOWN_ROLE_MAP: dict[str, frozenset[str]] = {
    "hotel_pms": HOTEL_ROLES | ACCOUNTS_ROLES,
    "restaurant_pos": RESTAURANT_ROLES | ACCOUNTS_ROLES,
    "accounts": ACCOUNTS_ROLES,
    "hrms_attendance": HR_ATTENDANCE_ROLES,
    "hrms_payroll": SALARY_ALLOWED_ROLES,
}

DRILLDOWN_TARGETS: dict[str, dict[str, str]] = {
    "room_revenue": {
        "module": "hotel_pms",
        "report": "Hotel Revenue Summary",
        "route": "/app/query-report/Hotel Revenue Summary",
    },
    "occupancy": {
        "module": "hotel_pms",
        "report": "Occupancy & Room Status",
        "route": "/app/query-report/Occupancy & Room Status",
    },
    "arrivals": {
        "module": "hotel_pms",
        "report": "Arrivals & Departures",
        "route": "/app/query-report/Arrivals & Departures",
    },
    "outstanding_folios": {
        "module": "hotel_pms",
        "report": "Outstanding Folios",
        "route": "/app/query-report/Outstanding Folios",
    },
    "restaurant_revenue": {
        "module": "restaurant_pos",
        "report": "Restaurant Daily Sales",
        "route": "/app/query-report/Restaurant Daily Sales",
    },
    "top_selling_items": {
        "module": "restaurant_pos",
        "report": "Item-wise Restaurant Sales",
        "route": "/app/query-report/Item-wise Restaurant Sales",
    },
    "gst_summary": {
        "module": "accounts",
        "report": "GST Summary",
        "route": "/app/query-report/GST Summary",
    },
    "money_received": {
        "module": "accounts",
        "report": "Payment Entry Summary",
        "route": "/app/query-report/Payment Entry Summary",
    },
    "payables": {
        "module": "accounts",
        "report": "Accounts Payable",
        "route": "/app/query-report/Accounts Payable",
    },
    "staff_attendance": {
        "module": "hrms_attendance",
        "report": "Monthly Attendance Sheet",
        "route": "/app/query-report/Monthly Attendance Sheet",
    },
    "staff_cost": {
        "module": "hrms_payroll",
        "report": "Salary Register",
        "route": "/app/query-report/Salary Register",
    },
}


def quantize_money(value: Decimal | int | float | str | None) -> Decimal:
    """Convert a numeric value to a 2-decimal-place Decimal without float arithmetic."""
    if value is None:
        return Decimal("0.00")
    if isinstance(value, Decimal):
        return value.quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)
    return Decimal(str(value)).quantize(MONEY_QUANTUM, rounding=ROUND_HALF_UP)


def _to_iso_date(value: str | date) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def can_view_salaries(user_roles: Iterable[str]) -> bool:
    """Return True only when the user holds HR Manager or Owner role."""
    return bool(set(user_roles) & SALARY_ALLOWED_ROLES)


def check_drilldown_permission(user_roles: Iterable[str], target_module: str) -> bool:
    """Verify the user has permission to drill down into the target module."""
    allowed = DRILLDOWN_ROLE_MAP.get(target_module)
    if allowed is None:
        raise ValueError(f"Unknown drill-down target module: {target_module}")
    if not (set(user_roles) & allowed):
        raise PermissionError(
            f"User roles {sorted(set(user_roles))} cannot drill down into '{target_module}'."
        )
    return True


def get_drilldown_target(user_roles: Iterable[str], metric_key: str) -> dict[str, str]:
    """Return the permission-checked drill-down report metadata for a dashboard metric."""
    target = DRILLDOWN_TARGETS.get(metric_key)
    if target is None:
        raise ValueError(f"Unknown dashboard metric key: {metric_key}")
    check_drilldown_permission(user_roles, target["module"])
    return dict(target)


class ReadOnlyDataSource(Protocol):
    """Read-only summary provider contract across Hotel, Restaurant, Accounts, and HRMS."""

    def get_hotel_summary(self, start_date: str, end_date: str) -> dict[str, Any]: ...

    def get_restaurant_summary(self, start_date: str, end_date: str) -> dict[str, Any]: ...

    def get_accounts_summary(self, start_date: str, end_date: str) -> dict[str, Any]: ...

    def get_hrms_summary(self, start_date: str, end_date: str) -> dict[str, Any]: ...


class SnapshotStore(Protocol):
    """Storage abstraction for Executive Snapshot records."""

    def save_snapshot(self, snapshot: ExecutiveSnapshot) -> ExecutiveSnapshot: ...

    def list_snapshots(self, start_date: str, end_date: str) -> list[ExecutiveSnapshot]: ...


@dataclass
class InMemorySnapshotStore:
    """In-memory snapshot store for unit tests and offline evaluation."""

    _records: dict[str, ExecutiveSnapshot] = field(default_factory=dict)

    def save_snapshot(self, snapshot: ExecutiveSnapshot) -> ExecutiveSnapshot:
        snapshot.validate()
        self._records[snapshot.snapshot_date] = snapshot
        return snapshot

    def list_snapshots(self, start_date: str, end_date: str) -> list[ExecutiveSnapshot]:
        return [
            snap
            for snap_date, snap in sorted(self._records.items())
            if start_date <= snap_date <= end_date
        ]


class _DefaultEmptyDataSource:
    """Fallback read-only data source returning zeroed summaries when no provider is wired."""

    def get_hotel_summary(self, start_date: str, end_date: str) -> dict[str, Any]:
        return {
            "room_revenue": Decimal("0.00"),
            "total_rooms": 0,
            "occupied_rooms": 0,
            "arrivals": 0,
            "departures": 0,
            "in_house_guests": 0,
            "outstanding_folios_count": 0,
            "outstanding_folios_amount": Decimal("0.00"),
            "booking_sources": [],
            "room_orders": [],
        }

    def get_restaurant_summary(self, start_date: str, end_date: str) -> dict[str, Any]:
        return {
            "restaurant_revenue": Decimal("0.00"),
            "bills_total": 0,
            "bills_by_type": {"Dine-in": 0, "Takeaway": 0, "Room": 0},
            "in_house_orders_count": 0,
            "items_cooking_count": 0,
            "items_served_count": 0,
            "top_selling_items": [],
        }

    def get_accounts_summary(self, start_date: str, end_date: str) -> dict[str, Any]:
        return {
            "money_received": Decimal("0.00"),
            "payables": Decimal("0.00"),
            "gst_summary": {
                "cgst": Decimal("0.00"),
                "sgst": Decimal("0.00"),
                "igst": Decimal("0.00"),
            },
        }

    def get_hrms_summary(self, start_date: str, end_date: str) -> dict[str, Any]:
        return {
            "Hotel": {
                "headcount": 0,
                "present": 0,
                "on_leave": 0,
                "absent": 0,
                "staff_cost": Decimal("0.00"),
            },
            "Restaurant": {
                "headcount": 0,
                "present": 0,
                "on_leave": 0,
                "absent": 0,
                "staff_cost": Decimal("0.00"),
            },
        }

    def get_weekly_revenue(self, start_date: str, end_date: str) -> list[dict[str, Any]]:
        return [
            {
                "day": day,
                "date": "",
                "rooms": Decimal("0.00"),
                "restaurant": Decimal("0.00"),
            }
            for day in DAYS_OF_WEEK
        ]


def _build_weekly_revenue_series(
    source: Any,
    hotel: dict[str, Any],
    restaurant: dict[str, Any],
    start_iso: str,
    end_iso: str,
) -> list[dict[str, Any]]:
    """Normalize 7-day Mon-Sun rooms vs restaurant revenue into Decimal-safe series."""
    raw_series: Any = None
    get_weekly = getattr(source, "get_weekly_revenue", None)
    if callable(get_weekly):
        raw_series = get_weekly(start_iso, end_iso)
    elif "weekly_revenue_series" in hotel:
        raw_series = hotel.get("weekly_revenue_series")

    by_day: dict[str, dict[str, Any]] = {
        day: {"day": day, "date": "", "rooms": Decimal("0.00"), "restaurant": Decimal("0.00")}
        for day in DAYS_OF_WEEK
    }

    if isinstance(raw_series, list):
        for idx, entry in enumerate(raw_series):
            if not isinstance(entry, dict):
                continue
            day_key = str(entry.get("day") or (DAYS_OF_WEEK[idx] if idx < len(DAYS_OF_WEEK) else ""))
            if day_key in by_day:
                by_day[day_key]["date"] = str(entry.get("date", ""))
                by_day[day_key]["rooms"] = quantize_money(entry.get("rooms", 0))
                by_day[day_key]["restaurant"] = quantize_money(entry.get("restaurant", 0))
    elif isinstance(raw_series, dict):
        for day_key, entry in raw_series.items():
            if day_key in by_day and isinstance(entry, dict):
                by_day[day_key]["date"] = str(entry.get("date", ""))
                by_day[day_key]["rooms"] = quantize_money(entry.get("rooms", 0))
                by_day[day_key]["restaurant"] = quantize_money(entry.get("restaurant", 0))

    weekly_rooms = hotel.get("weekly_room_revenue")
    if isinstance(weekly_rooms, dict):
        for day_key, val in weekly_rooms.items():
            if day_key in by_day:
                by_day[day_key]["rooms"] = quantize_money(val)

    weekly_rest = restaurant.get("weekly_restaurant_revenue")
    if isinstance(weekly_rest, dict):
        for day_key, val in weekly_rest.items():
            if day_key in by_day:
                by_day[day_key]["restaurant"] = quantize_money(val)

    series: list[dict[str, Any]] = []
    for day in DAYS_OF_WEEK:
        row = by_day[day]
        rooms = quantize_money(row["rooms"])
        rest = quantize_money(row["restaurant"])
        series.append(
            {
                "day": day,
                "date": row["date"],
                "rooms": rooms,
                "restaurant": rest,
                "total": quantize_money(rooms + rest),
            }
        )
    return series


def _aggregate_staff_by_profit_centre(
    hrms_summary: dict[str, Any],
    *,
    include_salaries: bool,
) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for centre in ("Hotel", "Restaurant"):
        raw = hrms_summary.get(centre, {})
        entry: dict[str, Any] = {
            "cost_center": centre,
            "headcount": int(raw.get("headcount", 0)),
            "present": int(raw.get("present", 0)),
            "on_leave": int(raw.get("on_leave", 0)),
            "absent": int(raw.get("absent", 0)),
            "salary_redacted": not include_salaries,
            "staff_cost": quantize_money(raw.get("staff_cost", 0)) if include_salaries else None,
        }
        result[centre] = entry
    return result


def redact_salary_fields(metrics: dict[str, Any], user_roles: Iterable[str]) -> dict[str, Any]:
    """Return a copy of metrics with salary/staff_cost redacted for non-HR/non-Owner roles."""
    if can_view_salaries(user_roles):
        return metrics

    redacted = dict(metrics)
    staff_map = metrics.get("staff_by_profit_centre")
    if isinstance(staff_map, dict):
        new_staff: dict[str, Any] = {}
        for centre, stats in staff_map.items():
            if isinstance(stats, dict):
                updated = dict(stats)
                updated["staff_cost"] = None
                updated["salary_redacted"] = True
                new_staff[centre] = updated
            else:
                new_staff[centre] = stats
        redacted["staff_by_profit_centre"] = new_staff
    return redacted


def get_executive_kpis(
    start_date: str | date,
    end_date: str | date | None = None,
    *,
    user_roles: Iterable[str] = ("Owner",),
    data_source: ReadOnlyDataSource | None = None,
) -> dict[str, Any]:
    """Aggregate read-only Executive KPIs for a single date or date range."""
    roles = set(user_roles)
    if not (roles & EXECUTIVE_DASHBOARD_ROLES):
        raise PermissionError(
            "Executive dashboard is restricted to Owner and Executive roles."
        )

    start_iso = _to_iso_date(start_date)
    end_iso = _to_iso_date(end_date) if end_date is not None else start_iso
    if end_iso < start_iso:
        raise ValueError("end_date cannot be earlier than start_date")

    source = data_source or _DefaultEmptyDataSource()
    hotel = source.get_hotel_summary(start_iso, end_iso)
    restaurant = source.get_restaurant_summary(start_iso, end_iso)
    accounts = source.get_accounts_summary(start_iso, end_iso)
    hrms = source.get_hrms_summary(start_iso, end_iso)

    room_revenue = quantize_money(hotel.get("room_revenue", 0))
    restaurant_revenue = quantize_money(restaurant.get("restaurant_revenue", 0))
    total_revenue = quantize_money(room_revenue + restaurant_revenue)

    if total_revenue > Decimal("0.00"):
        hotel_share_pct = quantize_money((room_revenue / total_revenue) * HUNDRED)
        restaurant_share_pct = quantize_money((restaurant_revenue / total_revenue) * HUNDRED)
    else:
        hotel_share_pct = Decimal("0.00")
        restaurant_share_pct = Decimal("0.00")

    total_rooms = int(hotel.get("total_rooms", 0))
    occupied_rooms = int(hotel.get("occupied_rooms", 0))
    occupancy_pct = (
        quantize_money((Decimal(occupied_rooms) / Decimal(total_rooms)) * HUNDRED)
        if total_rooms > 0
        else Decimal("0.00")
    )

    raw_gst = accounts.get("gst_summary", {})
    cgst = quantize_money(raw_gst.get("cgst", 0))
    sgst = quantize_money(raw_gst.get("sgst", 0))
    igst = quantize_money(raw_gst.get("igst", 0))
    total_gst = quantize_money(cgst + sgst + igst)

    top_items = [
        {
            "item_code": item.get("item_code", ""),
            "item_name": item.get("item_name", ""),
            "qty": int(item.get("qty", 0)),
            "revenue": quantize_money(item.get("revenue", 0)),
        }
        for item in restaurant.get("top_selling_items", [])
    ]
    top_items.sort(key=lambda item: (item["revenue"], item["qty"]), reverse=True)

    booking_sources = []
    for src in hotel.get("booking_sources", []):
        src_rev = quantize_money(src.get("revenue", 0))
        share = (
            quantize_money((src_rev / room_revenue) * HUNDRED)
            if room_revenue > Decimal("0.00")
            else Decimal("0.00")
        )
        booking_sources.append(
            {
                "category": src.get("category", "Offline"),
                "source": src.get("source", ""),
                "bookings_count": int(src.get("bookings_count", 0)),
                "revenue": src_rev,
                "share_pct": share,
            }
        )
    booking_sources.sort(key=lambda src: src["revenue"], reverse=True)

    include_salaries = can_view_salaries(roles)
    staff_by_profit_centre = _aggregate_staff_by_profit_centre(
        hrms, include_salaries=include_salaries
    )

    weekly_revenue_series = _build_weekly_revenue_series(
        source, hotel, restaurant, start_iso, end_iso
    )

    food_cost = quantize_money(restaurant.get("food_cost", 0))
    if "food_cost" in restaurant and restaurant_revenue > Decimal("0.00"):
        food_cost_pct = quantize_money((food_cost / restaurant_revenue) * HUNDRED)
    elif "food_cost_pct" in restaurant:
        food_cost_pct = quantize_money(restaurant.get("food_cost_pct"))
    else:
        food_cost_pct = Decimal("0.00")

    food_cost_target_pct = quantize_money(
        restaurant.get("food_cost_target_pct", DEFAULT_FOOD_COST_TARGET_PCT)
    )
    food_cost_alert = food_cost_pct > food_cost_target_pct

    alerts: list[str] = []
    if food_cost_alert:
        alerts.append(
            f"Food cost is {food_cost_pct}% vs {food_cost_target_pct}% target."
        )

    return {
        "period": {"start_date": start_iso, "end_date": end_iso},
        "revenue": {
            "room_revenue": room_revenue,
            "restaurant_revenue": restaurant_revenue,
            "total_revenue": total_revenue,
            "hotel_share_pct": hotel_share_pct,
            "restaurant_share_pct": restaurant_share_pct,
        },
        "weekly_revenue_series": weekly_revenue_series,
        "hotel": {
            "occupancy_pct": occupancy_pct,
            "occupied_rooms": occupied_rooms,
            "total_rooms": total_rooms,
            "arrivals": int(hotel.get("arrivals", 0)),
            "departures": int(hotel.get("departures", 0)),
            "in_house_guests": int(hotel.get("in_house_guests", 0)),
            "outstanding_folios": {
                "count": int(hotel.get("outstanding_folios_count", 0)),
                "amount": quantize_money(hotel.get("outstanding_folios_amount", 0)),
            },
        },
        "restaurant": {
            "bills_total": int(restaurant.get("bills_total", 0)),
            "bills_by_type": dict(restaurant.get("bills_by_type", {})),
            "top_selling_items": top_items,
            "food_cost": food_cost,
            "food_cost_pct": food_cost_pct,
            "food_cost_target_pct": food_cost_target_pct,
            "food_cost_alert": food_cost_alert,
        },
        "accounts": {
            "money_received": quantize_money(accounts.get("money_received", 0)),
            "payables": quantize_money(accounts.get("payables", 0)),
            "gst_summary": {
                "cgst": cgst,
                "sgst": sgst,
                "igst": igst,
                "total_gst": total_gst,
            },
        },
        "booking_source_revenue": booking_sources,
        "staff_by_profit_centre": staff_by_profit_centre,
        "alerts": alerts,
    }


def generate_daily_snapshot(
    snapshot_date: str | date | None = None,
    *,
    data_source: ReadOnlyDataSource | None = None,
    snapshot_store: SnapshotStore | None = None,
) -> ExecutiveSnapshot:
    """Generate and persist the nightly Executive Snapshot for a given business date."""
    target_date = _to_iso_date(snapshot_date or date.today())
    metrics = get_executive_kpis(
        target_date,
        target_date,
        user_roles=("Owner",),
        data_source=data_source,
    )
    snapshot = ExecutiveSnapshot(
        snapshot_date=target_date,
        generated_at=datetime.now(UTC).isoformat(),
        metrics_json=serialize_metrics(metrics),
    )
    snapshot.validate()

    if snapshot_store is not None:
        return snapshot_store.save_snapshot(snapshot)

    try:
        import frappe  # type: ignore[import-not-found]

        doc = frappe.get_doc(
            {
                "doctype": "Executive Snapshot",
                "snapshot_date": snapshot.snapshot_date,
                "generated_at": snapshot.generated_at,
                "metrics_json": snapshot.metrics_json,
            }
        )
        doc.insert(ignore_permissions=True)
        return doc
    except ImportError:
        return snapshot


def get_snapshot_history(
    start_date: str | date,
    end_date: str | date,
    *,
    user_roles: Iterable[str] = ("Owner",),
    snapshot_store: SnapshotStore | None = None,
) -> list[dict[str, Any]]:
    """Retrieve historical Executive Snapshots, enforcing dashboard and salary permissions."""
    roles = set(user_roles)
    if not (roles & EXECUTIVE_DASHBOARD_ROLES):
        raise PermissionError(
            "Executive snapshot history is restricted to Owner and Executive roles."
        )

    start_iso = _to_iso_date(start_date)
    end_iso = _to_iso_date(end_date)
    if end_iso < start_iso:
        raise ValueError("end_date cannot be earlier than start_date")

    if snapshot_store is None:
        return []

    history: list[dict[str, Any]] = []
    for snap in snapshot_store.list_snapshots(start_iso, end_iso):
        metrics = redact_salary_fields(snap.get_metrics(), roles)
        history.append(
            {
                "snapshot_date": snap.snapshot_date,
                "generated_at": snap.generated_at,
                "metrics": metrics,
            }
        )
    return history
