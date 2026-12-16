from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from hotel_pms.services.decimal_utils import ZERO, quantize_money, to_decimal

ACTIVE_RESERVATION_STATUSES = frozenset({"Draft", "Confirmed", "Checked In"})
DEFAULT_WEEKEND_DAYS = (4, 5)  # Friday (4) and Saturday (5) nights


class ReservationOverlapError(ValueError):
    """Raised when an active reservation overlaps an existing booking on the same room."""


class MissingBookingSourceError(ValueError):
    """Raised when a reservation is saved without a mandatory booking source."""


class InvalidDateRangeError(ValueError):
    """Raised when check-out date is not strictly after check-in date."""


def parse_date(value: date | datetime | str) -> date:
    """Parse a date, datetime, or ISO date string into a datetime.date."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value).split("T", maxsplit=1)[0])


def _get_attr(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _set_attr(obj: Any, key: str, value: Any) -> None:
    if isinstance(obj, dict):
        obj[key] = value
    else:
        setattr(obj, key, value)


def calculate_stay_amount(
    check_in_date: date | datetime | str,
    check_out_date: date | datetime | str,
    base_rate: Decimal | int | float | str,
    rate_plans: list[Any] | None = None,
    weekend_days: tuple[int, ...] = DEFAULT_WEEKEND_DAYS,
) -> Decimal:
    """Calculate total room stay amount night-by-night using Decimal precision."""
    start = parse_date(check_in_date)
    end = parse_date(check_out_date)
    if end <= start:
        raise InvalidDateRangeError("Check-out date must be after check-in date.")

    fallback_rate = to_decimal(base_rate)
    plans = rate_plans or []
    total = ZERO
    current = start

    while current < end:
        night_rate = fallback_rate
        for plan in plans:
            is_active = _get_attr(plan, "is_active", 1)
            if not is_active:
                continue
            valid_from = parse_date(_get_attr(plan, "valid_from"))
            valid_to = parse_date(_get_attr(plan, "valid_to"))
            if valid_from <= current <= valid_to:
                if current.weekday() in weekend_days:
                    night_rate = to_decimal(_get_attr(plan, "weekend_rate", fallback_rate))
                else:
                    night_rate = to_decimal(_get_attr(plan, "weekday_rate", fallback_rate))
                break
        total += night_rate
        current += timedelta(days=1)

    return quantize_money(total)


def check_room_overlap(
    room: str | None,
    check_in_date: date | datetime | str,
    check_out_date: date | datetime | str,
    existing_reservations: list[Any],
    exclude_reservation_id: str | None = None,
) -> None:
    """Ensure no active reservation overlaps [check_in_date, check_out_date) for the same room."""
    if not room:
        return

    new_start = parse_date(check_in_date)
    new_end = parse_date(check_out_date)

    for existing in existing_reservations:
        existing_id = _get_attr(existing, "name") or _get_attr(existing, "id")
        if exclude_reservation_id and existing_id == exclude_reservation_id:
            continue
        if _get_attr(existing, "room") != room:
            continue
        status = _get_attr(existing, "status", "Confirmed")
        if status not in ACTIVE_RESERVATION_STATUSES:
            continue

        ex_start = parse_date(_get_attr(existing, "check_in_date"))
        ex_end = parse_date(_get_attr(existing, "check_out_date"))
        if new_start < ex_end and new_end > ex_start:
            raise ReservationOverlapError(
                f"Room {room} already has an active reservation ({existing_id or 'existing'}) "
                f"from {ex_start.isoformat()} to {ex_end.isoformat()}."
            )


def resolve_applied_rule(
    booking_source: Any,
    partner_rule: Any | None = None,
) -> dict[str, str]:
    """Resolve discount and commission rates in order: partner -> booking source -> none."""
    if not booking_source:
        raise MissingBookingSourceError("Booking Source is mandatory for every reservation.")

    source_name = _get_attr(booking_source, "source_name") or _get_attr(booking_source, "name", "")
    collection_model = _get_attr(booking_source, "collection_model", "Guest Pays Hotel")

    if partner_rule is not None:
        discount_rate = quantize_money(_get_attr(partner_rule, "discount_rate", ZERO))
        commission_rate = quantize_money(_get_attr(partner_rule, "commission_rate", ZERO))
        rule_source = "partner"
    else:
        discount_rate = quantize_money(_get_attr(booking_source, "default_discount_rate", ZERO))
        commission_rate = quantize_money(_get_attr(booking_source, "default_commission_rate", ZERO))
        rule_source = "booking_source" if (discount_rate > ZERO or commission_rate > ZERO) else "none"

    return {
        "rule_source": rule_source,
        "booking_source": str(source_name),
        "collection_model": str(collection_model),
        "discount_rate": str(discount_rate),
        "commission_rate": str(commission_rate),
    }


def validate_reservation(
    reservation: Any,
    existing_reservations: list[Any] | None = None,
    booking_source_doc: Any | None = None,
    partner_rule: Any | None = None,
) -> dict[str, str] | None:
    """Validate booking source, date range, room overlap, and freeze the applied rule snapshot."""
    booking_source = _get_attr(reservation, "booking_source")
    if not booking_source:
        raise MissingBookingSourceError("Booking Source is mandatory for every reservation.")

    check_in = _get_attr(reservation, "check_in_date")
    check_out = _get_attr(reservation, "check_out_date")
    if not check_in or not check_out:
        raise InvalidDateRangeError("Both check_in_date and check_out_date are required.")

    start = parse_date(check_in)
    end = parse_date(check_out)
    if end <= start:
        raise InvalidDateRangeError("Check-out date must be strictly after check-in date.")

    if existing_reservations is not None:
        check_room_overlap(
            room=_get_attr(reservation, "room"),
            check_in_date=start,
            check_out_date=end,
            existing_reservations=existing_reservations,
            exclude_reservation_id=_get_attr(reservation, "name") or _get_attr(reservation, "id"),
        )

    existing_snapshot = _get_attr(reservation, "applied_rule_snapshot")
    if existing_snapshot:
        if isinstance(existing_snapshot, str):
            return json.loads(existing_snapshot)
        return dict(existing_snapshot)

    if booking_source_doc is not None:
        snapshot = resolve_applied_rule(booking_source_doc, partner_rule=partner_rule)
        _set_attr(reservation, "applied_rule_snapshot", json.dumps(snapshot, sort_keys=True))
        _set_attr(reservation, "applied_discount_rate", Decimal(snapshot["discount_rate"]))
        _set_attr(reservation, "applied_commission_rate", Decimal(snapshot["commission_rate"]))
        return snapshot

    return None
