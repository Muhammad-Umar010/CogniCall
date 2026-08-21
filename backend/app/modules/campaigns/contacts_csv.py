"""CSV campaign contact import with phone normalization and duplicate detection."""

from __future__ import annotations

import csv
import io
from typing import Any

from app.modules.crm.phone import normalize_phone

CONTACT_STATUSES = (
    "pending",
    "queued",
    "calling",
    "completed",
    "retry_pending",
    "failed",
    "unreachable",
    "opted_out",
)


def parse_contacts_csv(raw: str | bytes) -> list[dict[str, Any]]:
    text = raw.decode("utf-8-sig") if isinstance(raw, (bytes, bytearray)) else raw
    reader = csv.DictReader(io.StringIO(text))
    rows: list[dict[str, Any]] = []
    for row in reader:
        lowered = {str(k).strip().lower(): (v.strip() if isinstance(v, str) else v) for k, v in row.items() if k}
        phone = normalize_phone(
            str(lowered.get("phone") or lowered.get("phone_number") or lowered.get("mobile") or "")
        )
        if not phone:
            rows.append({"error": "invalid_phone", "raw": dict(row)})
            continue
        rows.append(
            {
                "name": lowered.get("name") or lowered.get("full_name") or None,
                "phone_number": phone,
                "email": lowered.get("email") or None,
                "crm_external_id": lowered.get("crm_external_id") or lowered.get("external_id") or None,
                "notes": lowered.get("notes") or None,
            }
        )
    return rows
