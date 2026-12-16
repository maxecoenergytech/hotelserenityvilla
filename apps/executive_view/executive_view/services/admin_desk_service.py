from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Protocol

from executive_view.services.dashboard_service import quantize_money

ADMIN_DESK_ROLES: frozenset[str] = frozenset(
    {"Hotel Manager", "Restaurant Manager", "HR Manager", "Owner", "System Manager"}
)

APPROVAL_ROLE_MAP: dict[str, frozenset[str]] = {
    "Discount": frozenset({"Hotel Manager", "Restaurant Manager", "Owner", "System Manager"}),
    "Void order": frozenset({"Restaurant Manager", "Hotel Manager", "Owner", "System Manager"}),
    "Leave": frozenset({"HR Manager", "Owner", "System Manager"}),
}

_REQUEST_TYPE_ALIASES: dict[str, str] = {
    "discount": "Discount",
    "void order": "Void order",
    "void_order": "Void order",
    "leave": "Leave",
}


def _to_iso_date(value: str | date | None) -> str:
    if value is None:
        return date.today().isoformat()
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def normalize_request_type(request_type: str) -> str:
    """Normalize supported approval request types to canonical labels."""
    key = (request_type or "").strip().lower()
    canonical = _REQUEST_TYPE_ALIASES.get(key)
    if canonical is None:
        raise ValueError(f"Unsupported approval request type: {request_type!r}")
    return canonical


def check_admin_desk_permission(user_roles: Iterable[str]) -> set[str]:
    """Ensure the caller holds at least one Administrative Desk role."""
    roles = set(user_roles)
    if not (roles & ADMIN_DESK_ROLES):
        raise PermissionError(
            "Administrative Desk is restricted to Hotel Manager, Restaurant Manager, "
            "HR Manager, Owner, and System Manager roles."
        )
    return roles


def check_approval_permission(user_roles: Iterable[str], request_type: str) -> str:
    """Validate that user_roles may approve the given request_type and return canonical type."""
    roles = check_admin_desk_permission(user_roles)
    canonical = normalize_request_type(request_type)
    allowed = APPROVAL_ROLE_MAP[canonical]
    if not (roles & allowed):
        raise PermissionError(
            f"User roles {sorted(roles)} cannot approve '{canonical}' requests."
        )
    return canonical


class AdminDeskDataSource(Protocol):
    """Data provider contract for Administrative Desk KPIs, approvals, and alerts."""

    def get_admin_kpis(self, business_date: str) -> dict[str, Any]: ...

    def get_pending_approvals(self, business_date: str) -> list[dict[str, Any]]: ...

    def get_admin_alerts(self, business_date: str) -> dict[str, Any]: ...

    def approve_request(
        self, request_type: str, request_id: str, *, approved_by_roles: list[str]
    ) -> dict[str, Any]: ...


class _DefaultAdminDeskDataSource:
    """Fallback data source returning empty/zeroed Administrative Desk data."""

    def get_admin_kpis(self, business_date: str) -> dict[str, Any]:
        return {
            "arrivals_today": 0,
            "departures_today": 0,
            "open_restaurant_orders": 0,
            "rooms_out_of_order": 0,
        }

    def get_pending_approvals(self, business_date: str) -> list[dict[str, Any]]:
        return []

    def get_admin_alerts(self, business_date: str) -> dict[str, Any]:
        return {
            "low_stock": [],
            "absent_staff": [],
            "nightly_backup_status": {
                "status": "OK",
                "last_backup_at": None,
                "message": "Nightly backup completed.",
            },
        }

    def approve_request(
        self, request_type: str, request_id: str, *, approved_by_roles: list[str]
    ) -> dict[str, Any]:
        return {
            "request_type": request_type,
            "request_id": request_id,
            "status": "Approved",
            "amount": Decimal("0.00"),
            "approved_by_roles": approved_by_roles,
        }


def get_admin_desk_summary(
    business_date: str | date | None = None,
    *,
    user_roles: Iterable[str] = ("Owner",),
    data_source: AdminDeskDataSource | None = None,
) -> dict[str, Any]:
    """Return Administrative Desk KPIs, pending approvals, and operational alerts."""
    roles = check_admin_desk_permission(user_roles)
    target_date = _to_iso_date(business_date)
    source = data_source or _DefaultAdminDeskDataSource()

    raw_kpis = source.get_admin_kpis(target_date)
    raw_approvals = source.get_pending_approvals(target_date)
    raw_alerts = source.get_admin_alerts(target_date)

    kpis = {
        "arrivals_today": int(raw_kpis.get("arrivals_today", 0)),
        "departures_today": int(raw_kpis.get("departures_today", 0)),
        "open_restaurant_orders": int(raw_kpis.get("open_restaurant_orders", 0)),
        "rooms_out_of_order": int(raw_kpis.get("rooms_out_of_order", 0)),
    }

    pending_approvals: list[dict[str, Any]] = []
    for item in raw_approvals:
        canonical_type = normalize_request_type(str(item.get("request_type", "")))
        allowed_for_type = APPROVAL_ROLE_MAP[canonical_type]
        raw_amount = item.get("amount")
        amount = quantize_money(raw_amount) if raw_amount is not None else Decimal("0.00")
        pending_approvals.append(
            {
                "request_type": canonical_type,
                "request_id": str(item.get("request_id", "")),
                "title": str(item.get("title", "")),
                "requested_by": str(item.get("requested_by", "")),
                "amount": amount,
                "status": str(item.get("status", "Pending")),
                "can_approve": bool(roles & allowed_for_type),
            }
        )

    backup_raw = raw_alerts.get("nightly_backup_status", {})
    if isinstance(backup_raw, str):
        backup_status = {
            "status": backup_raw,
            "last_backup_at": None,
            "message": f"Nightly backup status: {backup_raw}",
        }
    else:
        backup_status = {
            "status": str(backup_raw.get("status", "OK")),
            "last_backup_at": backup_raw.get("last_backup_at"),
            "message": str(backup_raw.get("message", "Nightly backup completed.")),
        }

    low_stock = [
        {
            "item_code": str(entry.get("item_code", "")),
            "item_name": str(entry.get("item_name", "")),
            "qty": quantize_money(entry.get("qty", 0)),
            "reorder_level": quantize_money(entry.get("reorder_level", 0)),
        }
        if isinstance(entry, dict)
        else {"item_code": "", "item_name": str(entry), "qty": Decimal("0.00"), "reorder_level": Decimal("0.00")}
        for entry in raw_alerts.get("low_stock", [])
    ]

    absent_staff = [
        {
            "employee_name": str(entry.get("employee_name", "")),
            "department": str(entry.get("department", "")),
        }
        if isinstance(entry, dict)
        else {"employee_name": str(entry), "department": ""}
        for entry in raw_alerts.get("absent_staff", [])
    ]

    return {
        "business_date": target_date,
        "kpis": kpis,
        "pending_approvals": pending_approvals,
        "alerts": {
            "low_stock": low_stock,
            "absent_staff": absent_staff,
            "nightly_backup_status": backup_status,
        },
    }


def approve_pending_request(
    request_type: str,
    request_id: str,
    user_roles: Iterable[str] = ("Owner",),
    *,
    data_source: AdminDeskDataSource | None = None,
) -> dict[str, Any]:
    """Approve a pending Discount, Void order, or Leave request with strict role validation."""
    canonical_type = check_approval_permission(user_roles, request_type)
    clean_id = (request_id or "").strip()
    if not clean_id:
        raise ValueError("request_id must not be empty.")

    source = data_source or _DefaultAdminDeskDataSource()
    result = source.approve_request(
        canonical_type,
        clean_id,
        approved_by_roles=sorted(set(user_roles)),
    )

    return {
        "request_type": canonical_type,
        "request_id": clean_id,
        "status": str(result.get("status", "Approved")),
        "amount": quantize_money(result.get("amount", 0)),
        "approved_by_roles": list(result.get("approved_by_roles", sorted(set(user_roles)))),
    }
