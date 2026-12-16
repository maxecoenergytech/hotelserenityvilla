from __future__ import annotations

DEFAULT_ROLES = [
    "Hotel Manager",
    "Front Desk",
    "Housekeeping",
    "Accountant",
]

DEFAULT_BOOKING_SOURCES = [
    {
        "source_name": "Walk-in",
        "category": "Offline",
        "collection_model": "Guest Pays Hotel",
        "default_discount_rate": "0.00",
        "default_commission_rate": "0.00",
        "is_active": 1,
    },
    {
        "source_name": "Direct Website",
        "category": "Online",
        "collection_model": "Guest Pays Hotel",
        "default_discount_rate": "0.00",
        "default_commission_rate": "0.00",
        "is_active": 1,
    },
    {
        "source_name": "Phone / Email",
        "category": "Offline",
        "collection_model": "Guest Pays Hotel",
        "default_discount_rate": "0.00",
        "default_commission_rate": "0.00",
        "is_active": 1,
    },
]


def execute() -> None:
    """Seed initial roles and default booking sources when running inside Frappe."""
    try:
        import frappe
    except ImportError:
        return

    for role_name in DEFAULT_ROLES:
        if not frappe.db.exists("Role", role_name):
            frappe.get_doc({"doctype": "Role", "role_name": role_name, "desk_access": 1}).insert(
                ignore_permissions=True
            )

    for source in DEFAULT_BOOKING_SOURCES:
        if not frappe.db.exists("Booking Source", source["source_name"]):
            frappe.get_doc({"doctype": "Booking Source", **source}).insert(
                ignore_permissions=True
            )
