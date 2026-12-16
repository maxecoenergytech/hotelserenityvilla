# Initial Security & Architecture Review Report

**Reviewers:** Security & Compliance Reviewer + Solution Architect
**Date:** December 16, 2026
**Scope:** `apps/hotel_pms`, `apps/restaurant_pos`, `apps/executive_view`, `website/`, `infra/`

---

## 1. Architecture & Boundary Verification

| Check | Result | Evidence |
| --- | --- | --- |
| No ERPNext core edits | **Pass** | All logic lives in `apps/hotel_pms`, `apps/restaurant_pos`, `apps/executive_view` |
| One-way dependency (`restaurant_pos` -> `hotel_pms.public_api`) | **Pass** | `hotel_pms` has 0 imports of `restaurant_pos`; `DefaultHotelPmsClient` imports only `hotel_pms.public_api` |
| Read-only `executive_view` | **Pass** | `dashboard_service.py` and `daily_activity.py` perform read-only aggregation and redact salaries for non-HR/non-Owner roles |
| Precision-safe money math (`D8`) | **Pass** | Uses `Decimal` with `ROUND_HALF_UP` across folios, commissions, POS totals, and KPIs |
| Static website isolation (`D6`) | **Pass** | `website/src/data/site.config.json` holds zero secrets and zero guest/business data; reports link to portal domain |

---

## 2. Security Findings & Remediations Applied

| ID | Severity | Finding | Remediation Applied |
| --- | --- | --- | --- |
| SEC-01 | **High** | `hotel_pms/public_api.py` exposed `@frappe.whitelist()` methods (`get_inhouse_rooms`, `post_room_charge`, `update_room_charge_status`) without explicit role checks when running inside Frappe. | Added `_require_pos_or_hotel_role()` enforcing `frappe.only_for(("Waiter", "Restaurant Manager", "Front Desk", "Hotel Manager", "System Manager"))` on all three endpoints. |
| SEC-02 | **Medium** | `hotel_pms/services/id_document_service.py` fell back to `DEFAULT_ENCRYPTION_SECRET` even if `HOTEL_PMS_ID_SECRET` was unset in production. | Updated `_derive_key_bytes` to raise `RuntimeError` if `HOTEL_PMS_ENV=production` and `HOTEL_PMS_ID_SECRET` is not set. |
| SEC-03 | **Info** | `infra/docker-compose.yml` binds Frappe web port to `127.0.0.1:8080` only (behind `cloudflared`). | Confirmed no public ports exposed; external access relies on Cloudflare Tunnel. |

---

## 3. Remaining Pre-Production Checks (Requires Staging Server)
1. Run `ruff check apps/` and `Semgrep` in CI (`P0-01`, `P6-02`).
2. Verify Frappe `Guest ID Document` private file attachments return HTTP 403 for unauthenticated requests and unauthorized roles on staging (`P3-02`).
3. Run `OWASP ZAP`, `Trivy`, and `ClamAV` upload checks on staging (`P6-02`).
