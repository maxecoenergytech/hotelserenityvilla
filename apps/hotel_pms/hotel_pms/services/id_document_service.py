from __future__ import annotations

import base64
import hashlib
import hmac
import os
from datetime import date, datetime, timezone
from typing import Any

DEFAULT_ENCRYPTION_SECRET = "hotel-pms-dev-id-secret-key"


def mask_id_number(id_number: str) -> tuple[str, str]:
    """Return (masked_display, last_4_digits) for an ID number."""
    cleaned = "".join(str(id_number).split())
    if not cleaned:
        return ("", "")
    last_4 = cleaned[-4:]
    masked_prefix = "*" * max(0, len(cleaned) - 4)
    return (f"{masked_prefix}{last_4}", last_4)


def _derive_key_bytes(secret_key: bytes | str | None = None) -> bytes:
    if secret_key is not None:
        secret = secret_key.encode("utf-8") if isinstance(secret_key, str) else secret_key
        return hashlib.sha256(secret).digest()

    env_secret = os.environ.get("HOTEL_PMS_ID_SECRET")
    if env_secret:
        return hashlib.sha256(env_secret.encode("utf-8")).digest()

    if os.environ.get("HOTEL_PMS_ENV", "").lower() == "production":
        raise RuntimeError("HOTEL_PMS_ID_SECRET must be set in production.")

    return hashlib.sha256(DEFAULT_ENCRYPTION_SECRET.encode("utf-8")).digest()


def _keystream(key: bytes, nonce: bytes, length: int) -> bytes:
    blocks: list[bytes] = []
    counter = 0
    while sum(len(b) for b in blocks) < length:
        blocks.append(hashlib.sha256(key + nonce + counter.to_bytes(4, "big")).digest())
        counter += 1
    return b"".join(blocks)[:length]


def encrypt_id_number(id_number: str, secret_key: bytes | str | None = None) -> str:
    """Encrypt an ID number with a random nonce and HMAC-SHA256 authentication tag."""
    key = _derive_key_bytes(secret_key)
    nonce = os.urandom(16)
    plaintext = str(id_number).encode("utf-8")
    stream = _keystream(key, nonce, len(plaintext))
    ciphertext = bytes(a ^ b for a, b in zip(plaintext, stream, strict=True))
    tag = hmac.new(key, nonce + ciphertext, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(nonce + tag + ciphertext).decode("ascii")


def decrypt_id_number(token: str, secret_key: bytes | str | None = None) -> str:
    """Verify HMAC tag and decrypt an encrypted ID number token."""
    key = _derive_key_bytes(secret_key)
    raw = base64.urlsafe_b64decode(token.encode("ascii"))
    if len(raw) < 48:
        raise ValueError("Invalid encrypted ID token.")
    nonce = raw[:16]
    tag = raw[16:48]
    ciphertext = raw[48:]
    expected_tag = hmac.new(key, nonce + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected_tag):
        raise ValueError("Encrypted ID token failed integrity verification.")
    stream = _keystream(key, nonce, len(ciphertext))
    plaintext = bytes(a ^ b for a, b in zip(ciphertext, stream, strict=True))
    return plaintext.decode("utf-8")


def record_view_access(
    document_id: str,
    viewed_by: str,
    reason: str = "",
    audit_log_store: list[dict[str, str]] | None = None,
    timestamp: str | None = None,
) -> dict[str, str]:
    """Record an audit log entry whenever a Guest ID Document or its files are viewed."""
    if not viewed_by:
        raise ValueError("viewed_by user is required for ID document view logging.")

    entry = {
        "document_id": str(document_id),
        "viewed_by": str(viewed_by),
        "viewed_at": timestamp or datetime.now(timezone.utc).isoformat(),
        "reason": str(reason),
    }
    if audit_log_store is not None:
        audit_log_store.append(entry)
    return entry


def is_retention_expired(
    retention_date: date | datetime | str | None,
    as_of_date: date | None = None,
) -> bool:
    """Return True if the retention date has passed relative to as_of_date (default today)."""
    if not retention_date:
        return False
    if isinstance(retention_date, datetime):
        target = retention_date.date()
    elif isinstance(retention_date, date):
        target = retention_date
    else:
        target = date.fromisoformat(str(retention_date).split("T", maxsplit=1)[0])
    reference = as_of_date or date.today()
    return target < reference


def purge_expired_id_documents() -> int:
    """Scheduled job to purge expired Guest ID Documents when running inside Frappe."""
    try:
        import frappe
    except ImportError:
        return 0

    today = frappe.utils.today()
    expired: list[Any] = frappe.get_all(
        "Guest ID Document",
        filters={"retention_date": ["<", today]},
        pluck="name",
    )
    for name in expired:
        frappe.delete_doc("Guest ID Document", name, ignore_permissions=True)
    return len(expired)
