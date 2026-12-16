# Architecture & Delivery Decision Log

**Date:** December 16, 2026
**Status:** Active (using Architecture Defaults)

| ID | Decision | Choice | Rationale | Reference |
| --- | --- | --- | --- | --- |
| D1 | Base platform | ERPNext / Frappe (never edit core) | Upgrade safety; built-in accounting, stock, GST | `docs/architecture.md` §1 |
| D2 | App boundaries | `hotel_pms`, `restaurant_pos`, `executive_view` + `Frappe HR` | Clean module isolation | `docs/architecture.md` §1, §3 |
| D3 | Tenancy | One site, one database, one company | Unified ledger and backups | `docs/architecture.md` §1 |
| D4 | Profit centres | Separate Cost Centers: `Hotel` and `Restaurant` | Independent P&L inside one ledger | `docs/architecture.md` §1 |
| D5 | Dependency direction | One-way: `restaurant_pos` -> `hotel_pms.public_api` | Hotel stays independent | `docs/architecture.md` §1, §5 |
| D6 | Reports hosting | Hosted inside portal domain; GitHub Pages links only | Avoids cross-site auth/CORS risks | `docs/architecture.md` §1, §5.6 |
| D7 | Remote access | Cloudflare Tunnel (`cloudflared`) | No open inbound router ports | `docs/architecture.md` §1, §6 |
| D8 | Money precision | Frappe `Currency` fields + `flt(..., 2)` / `Decimal` helpers | Prevents float rounding drift | `docs/architecture.md` §1 |
| D9 | Room-service revenue timing | Option A (recognised at check-out on single `Sales Invoice`) | Simple, audit-friendly; POS reads daily sales from `Table Order` | `docs/architecture.md` §4.6 |
| D10 | Website stack | Astro + Tailwind CSS (static, `site.config.json`) | Fast, accessible, zero secrets | `docs/architecture.md` §2, §5.6 |
