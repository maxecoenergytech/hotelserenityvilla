from __future__ import annotations

import json
from typing import Any

from hotel_pms.services.frappe_compat import FrappeDocument, throw_validation_error
from hotel_pms.services.id_document_service import (
    encrypt_id_number,
    mask_id_number,
    record_view_access,
)


class GuestIDDocument(FrappeDocument):
    def validate(self) -> None:
        raw_id = self.get("id_number_encrypted") or self.get("id_number")
        if raw_id and not self.get("last_4_digits"):
            _, last_4 = mask_id_number(str(raw_id))
            self.last_4_digits = last_4
            self.id_number_encrypted = encrypt_id_number(str(raw_id))
        if not self.get("retention_date"):
            throw_validation_error("Retention date is mandatory for Guest ID Document.")

    def log_view(self, viewed_by: str, reason: str = "") -> dict[str, str]:
        existing_raw = self.get("view_access_log") or "[]"
        logs: list[dict[str, str]] = (
            json.loads(existing_raw) if isinstance(existing_raw, str) else list(existing_raw)
        )
        entry = record_view_access(
            document_id=str(self.get("name") or ""),
            viewed_by=viewed_by,
            reason=reason,
            audit_log_store=logs,
        )
        self.view_access_log = json.dumps(logs)
        return entry

    def get_masked_id(self) -> str:
        last_4 = self.get("last_4_digits") or ""
        return f"****{last_4}" if last_4 else ""
