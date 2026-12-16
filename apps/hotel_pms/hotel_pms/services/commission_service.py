from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

from hotel_pms.services.decimal_utils import ZERO, quantize_money, to_decimal

NON_ACCRUING_RESERVATION_STATUSES = frozenset({"Cancelled", "No Show"})

VALID_COMMISSION_TRANSITIONS: dict[str, set[str]] = {
    "Accrued": {"Approved", "Reversed"},
    "Approved": {"Paid", "Reversed"},
    "Paid": set(),
    "Reversed": set(),
}


class InvalidCommissionTransitionError(ValueError):
    """Raised when an invalid Commission Entry status transition is attempted."""


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _set(obj: Any, key: str, value: Any) -> None:
    if isinstance(obj, dict):
        obj[key] = value
    else:
        setattr(obj, key, value)


def calculate_commission_basis(folio_charges: list[Any]) -> Decimal:
    """Sum net room charges before tax, excluding restaurant, extras, advances, and voided lines."""
    basis = ZERO
    for charge in folio_charges:
        if _get(charge, "is_voided", 0):
            continue
        if _get(charge, "charge_type") == "Room":
            basis += to_decimal(_get(charge, "net_amount", ZERO))
    return quantize_money(basis)


def _extract_commission_rate(reservation: Any) -> Decimal:
    snapshot = _get(reservation, "applied_rule_snapshot")
    if snapshot:
        if isinstance(snapshot, str):
            snapshot = json.loads(snapshot)
        if isinstance(snapshot, dict) and "commission_rate" in snapshot:
            return to_decimal(snapshot["commission_rate"])
    return to_decimal(_get(reservation, "applied_commission_rate", ZERO))


def calculate_commission_amount(
    reservation: Any,
    folio_charges: list[Any],
    sales_invoice_submitted: bool = True,
) -> Decimal:
    """Calculate commission owed from the reservation's immutable rule snapshot."""
    if not sales_invoice_submitted:
        return ZERO
    if _get(reservation, "status") in NON_ACCRUING_RESERVATION_STATUSES:
        return ZERO

    basis = calculate_commission_basis(folio_charges)
    rate = _extract_commission_rate(reservation)
    return quantize_money(basis * rate / Decimal("100"))


def build_commission_entry(
    reservation: Any,
    folio_charges: list[Any],
    sales_invoice: str | None = None,
    sales_invoice_submitted: bool = True,
) -> dict[str, Any] | None:
    """Build a Commission Entry payload, returning None if no commission accrues."""
    if not sales_invoice_submitted:
        return None
    if _get(reservation, "status") in NON_ACCRUING_RESERVATION_STATUSES:
        return None

    basis = calculate_commission_basis(folio_charges)
    rate = _extract_commission_rate(reservation)
    amount = quantize_money(basis * rate / Decimal("100"))
    if amount <= ZERO:
        return None

    partner = _get(reservation, "booking_partner")
    salesperson = _get(reservation, "salesperson")
    partner_type = "Sales Partner" if partner else "Sales Person"
    partner_or_salesperson = partner or salesperson or ""

    return {
        "reservation": _get(reservation, "name") or _get(reservation, "id", ""),
        "booking_source": _get(reservation, "booking_source", ""),
        "partner_type": partner_type,
        "partner_or_salesperson": partner_or_salesperson,
        "basis_amount": basis,
        "rate": rate,
        "commission_amount": amount,
        "status": "Accrued",
        "sales_invoice": sales_invoice or "",
        "payment_reference": "",
    }


def transition_commission_status(
    entry: Any,
    new_status: str,
    payment_reference: str | None = None,
) -> None:
    """Transition Commission Entry status (Accrued -> Approved -> Paid, or Reversed)."""
    current_status = _get(entry, "status", "Accrued")
    allowed = VALID_COMMISSION_TRANSITIONS.get(current_status, set())
    if new_status not in allowed:
        raise InvalidCommissionTransitionError(
            f"Cannot transition Commission Entry from {current_status} to {new_status}."
        )
    if new_status == "Paid" and not payment_reference:
        raise InvalidCommissionTransitionError(
            "A payment_reference is required when marking a Commission Entry as Paid."
        )
    _set(entry, "status", new_status)
    if payment_reference:
        _set(entry, "payment_reference", payment_reference)
