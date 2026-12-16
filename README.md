# Hospitality ERP (`hotel_pms`, `restaurant_pos`, `executive_view`, `website`)

Combined Hotel, Restaurant, Executive Dashboard, and HRMS ERP built on **ERPNext / Frappe** (on-premise local server) with a static **Astro + Tailwind** public website on **GitHub Pages**.

## Repository Layout

```text
hospitality-erp/
  apps/
    hotel_pms/          # Rooms, reservations, tape chart, guest ID library, folio, night audit, public_api
    restaurant_pos/     # Outlets, tables, POS orders, KOT, kitchen display, room-order integration
    executive_view/     # Read-only owner dashboard, number cards, daily snapshots, HRMS cost-centre reports
  website/              # Static Astro + Tailwind site for GitHub Pages (zero secrets/business data)
  infra/                # Docker Compose, Cloudflare Tunnel template, encrypted backup script, restore runbook
  docs/                 # Implementation plan, architecture, virtual team, decision log, API contracts
```

## Architecture Principles

- **No core edits:** ERPNext and Frappe HR are extended only via custom apps, hooks, fixtures, and patches.
- **One-way boundary:** `restaurant_pos` calls `hotel_pms.public_api` only; `hotel_pms` never imports `restaurant_pos`.
- **Single ledger, dual profit centres:** One ERPNext company with `Hotel` and `Restaurant` Cost Centers.
- **Data sovereignty:** All guest, ID proof, POS, HR, and financial data stays on the local server.

## Quick Verification (Local)

```bash
# Run Python unit tests for all custom apps
python -m unittest discover -s apps/hotel_pms/hotel_pms/tests -p "test_*.py"
python -m unittest discover -s apps/restaurant_pos/restaurant_pos/tests -p "test_*.py"
python -m unittest discover -s apps/executive_view/executive_view/tests -p "test_*.py"

# Build static website
cd website && npm install && npm run build
```
