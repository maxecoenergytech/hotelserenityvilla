# Orchestrator Kickoff & Ticket Backlog

**Role:** Orchestrator and Project Manager (per [docs/virtual-team.md](virtual-team.md) §7)
**Date:** December 16, 2026
**Source Documents:** [docs/implementation-plan.md](implementation-plan.md), [docs/architecture.md](architecture.md), [docs/decision-log.md](decision-log.md)

---

## 1. Project Summary (10 Lines)

1. Build a unified **Hotel, Restaurant, Executive, and HRMS ERP** on **ERPNext / Frappe** (`version-15`) hosted on the client's local server.
2. Pair it with a **static public website** (Astro + Tailwind) on **GitHub Pages** containing zero secrets and zero guest/business data.
3. Keep **Hotel** (`hotel_pms`) and **Restaurant** (`restaurant_pos`) as independent apps and profit centres under one company ledger.
4. Connect them via one strictly **one-way** contract (`v1`): `restaurant_pos` posts room-service charges to `hotel_pms.public_api` (view-only on guest folio).
5. Build `executive_view` as a **read-only** owner dashboard with daily snapshots, drill-downs, and profit-centre P&L.
6. Use **Frappe HR** for employees, shifts, attendance, leave, and payroll, posting staff costs to `Hotel` or `Restaurant` cost centres.
7. Store **guest registration & ID proof photos** privately on the local server with encrypted ID numbers, masking, view logs, and retention rules.
8. Track **booking sources, agents, salespeople, and commissions** as editable data rules with manager approval workflows.
9. Expose the local portal securely over **Cloudflare Tunnel** (no open inbound router ports), backed by nightly encrypted `restic` offsite backups.
10. Initial code/scaffolds exist locally; remaining work covers **client/accountant sign-offs, staging deployment, live ERPNext integration, security audit, UAT, and go-live**.

---

## 2. Open Decisions Status (`docs/architecture.md` §10)

| # | Decision / Risk | Default Used in Scaffold | Still Needs Confirmation From |
| --- | --- | --- | --- |
| 1 | Access method (Cloudflare Tunnel vs VPN) | Cloudflare Tunnel (`D7`) | Client (confirm tunnel vs staff VPN) |
| 2 | Room-service revenue timing (Option A vs B) | Option A at check-out (`D9`) | Client Accountant |
| 3 | Reports on GitHub site vs Portal link | Portal link only (`D6`) | Client sign-off |
| 4 | POS during server failure (recovery vs offline queue) | Recovery targets + UPS | Client (whether standby/offline POS needed) |
| 5 | Attendance method (manual, biometric, mobile) | Manual/template | Client (HRMS checklist §3) |
| 6 | Payroll statutory support (PF, ESI, PT) | Frappe HR + India Compliance | Client Accountant |
| 7 | E-invoicing requirement | Turnover-dependent | Client Accountant |
| 8 | Frappe / ERPNext version pin | `version-15` | Human Lead (verify India Compliance compat) |
| 9 | Code ownership & handover | Repository handover | Client & Legal contract |
| 10 | Single server vs standby machine | Single server + UPS | Client (tier selection) |
| 11 | Discount & commission rules (basis, payout timing, OTA net settlement) | Room charges only, check-out accrual | Client & Accountant (§4.6) |

---

## 3. Ticket Backlog (All Phases)

> **Rule:** One ticket, one owner, one reviewer. A builder never reviews its own work.

### Phase 0 — Foundation & Repo Hygiene
| ID | Title | Owner | Reviewer | Status | Acceptance Criteria |
| --- | --- | --- | --- | --- | --- |
| P0-01 | Repository layout, CI & Ruff lint | DevOps | Solution Architect | Scaffolded locally | `.github/workflows/ci.yml` passes `ruff check`, Python unit tests, and Astro build on GitHub push |
| P0-02 | Decision log & `v1` room-order contract | Solution Architect | Human Lead | Scaffolded locally | `docs/decision-log.md` and `docs/contracts/room-order-v1.md` reviewed and committed |
| P0-03 | Pin Frappe/ERPNext/India Compliance versions | DevOps | Solution Architect | Pending | Exact container tags & app branches pinned and verified in `infra/docker-compose.yml` |
| P0-04 | Commit initial codebase & configure branch protection | Orchestrator | Human Lead | Pending | `main` protected; PRs require CI pass + 1 reviewer approval |

### Phase 1 — Discovery & Sign-Off (1 week)
| ID | Title | Owner | Reviewer | Acceptance Criteria |
| --- | --- | --- | --- | --- |
| P1-01 | Complete client verification checklist (§11) | Business Analyst | Human Lead | All 19 items in `docs/implementation-plan.md` §11 marked Confirmed/Changed; placeholders filled |
| P1-02 | Hospitality process maps & edge cases | Business Analyst | Solution Architect | Mermaid flows & acceptance criteria for no-shows, early check-in, room moves, voids, split bills, group bookings |
| P1-03 | Accounting, GST, cost centres & payroll sign-off | ERPNext Functional Consultant | Client Accountant | Chart of accounts, `Hotel`/`Restaurant` cost centres, GST templates, OTA receivables, and Option A/B signed off |
| P1-04 | Legal review of Guest ID retention & foreign guest reporting | Security & Compliance | Client Legal Advisor | Accepted ID types, retention period, and Aadhaar/C-Form rules documented |

### Phase 2 — Server, Tunnel, Backups & Staging (1–2 weeks)
| ID | Title | Owner | Reviewer | Acceptance Criteria |
| --- | --- | --- | --- | --- |
| P2-01 | Provision local/staging Docker host & ERPNext site | DevOps | Solution Architect | `erpnext`, `hrms`, `india_compliance`, `hotel_pms`, `restaurant_pos`, `executive_view` install cleanly on one site |
| P2-02 | Configure Cloudflare Tunnel & firewall rules | DevOps | Security Reviewer | Portal reachable via HTTPS; zero open inbound router ports; admin/DB ports blocked externally |
| P2-03 | Nightly encrypted `restic` backup & staging restore test | DevOps | QA Engineer | `infra/backup.sh` runs nightly; full restore on staging verified and documented per `infra/restore-runbook.md` |
| P2-04 | Monitoring & alerting setup | DevOps | Human Lead | Uptime Kuma / Prometheus alerts for disk, memory, backup status, and `Integration Log` failures |

### Phase 3 — Hotel, Restaurant & HRMS Live Integration (2–3 weeks)
| ID | Title | Owner | Reviewer | Acceptance Criteria |
| --- | --- | --- | --- | --- |
| P3-01 | Verify `hotel_pms` DocTypes, tape chart UI & night audit in Frappe | Backend Dev (Hotel) + Frontend Dev | Solution Architect | Reservations, overlap lock, folio, check-out `Sales Invoice`, and night audit pass inside live ERPNext |
| P3-02 | Verify Guest ID private storage, encryption & view audit log | Backend Dev (Hotel) | Security Reviewer | Unauthenticated URL access returns 403; ID numbers masked; every view/download writes audit log |
| P3-03 | Verify `restaurant_pos` POS, KOT & kitchen display in Frappe | Backend Dev (Restaurant) + Frontend Dev | QA Engineer | Dine-in/takeaway/room orders, KOT routing, table transfer/merge, and bill split work on tablet/browser |
| P3-04 | Verify `room-order-v1` outbox, retries & voids on live Redis queue | Backend Dev (Restaurant) | Solution Architect | Duplicate idempotency keys ignored; out-of-order versions rejected; voids reverse folio line; POS never blocks |
| P3-05 | Configure Frappe HR departments, shifts, attendance & payroll | HRMS/Executive Dev | ERPNext Functional Consultant | Payroll run posts salary costs to `Hotel` and `Restaurant` cost centres; salaries hidden from non-HR roles |

### Phase 4 & 5 — Website Deployment & Executive Dashboard (2–4 weeks)
| ID | Title | Owner | Reviewer | Acceptance Criteria |
| --- | --- | --- | --- | --- |
| P4-01 | Populate real branding, photos, menu & portal URL in `site.config.json` | Frontend Dev | Technical Writer | `website/` deployed to GitHub Pages; enquiry Web Form posts to portal; zero secrets in repo |
| P5-01 | Verify `executive_view` number cards, drill-downs & nightly snapshot | HRMS/Executive Dev | Solution Architect | Live KPIs cached (~1 min); nightly `Executive Snapshot` runs; drill-downs enforce role permissions |

### Phase 6 & 7 — Security Audit, UAT & Go-Live (2 weeks)
| ID | Title | Owner | Reviewer | Acceptance Criteria |
| --- | --- | --- | --- | --- |
| P6-01 | Full end-to-end UAT & Playwright browser suite | QA Engineer | Business Analyst | Book → check-in → room-service order → check-out → ledger/stock/dashboard verified across all roles |
| P6-02 | Static analysis (`Semgrep`), `OWASP ZAP`, `Trivy` & upload scan | Security Reviewer | Independent Human Security Reviewer | Zero critical/high open vulnerabilities; upload size/type/ClamAV checks verified |
| P7-01 | User guides, admin manual & staff training | Technical Writer | Human Lead | Role-based guides (Front Desk, Kitchen, Waiter, HR, Accountant, Owner) & training completed |
| P7-02 | Production cut-over & go-live sign-off | DevOps + Human Lead | Client | Production backup verified, DNS/tunnel live, client sign-off signed |

---

## 4. Proposed Order of Work (First Two Weeks)

| Days | Focus | Tickets |
| --- | --- | --- |
| **1–2** | Commit current scaffold to Git, set up branch protection, pin Frappe `version-15` + `india_compliance` | `P0-01` to `P0-04` |
| **2–5** | Run client discovery workshop (close §11 checklist & §10 decisions) and accountant tax/ledger review | `P1-01` to `P1-04` |
| **4–8** | Stand up staging server with Docker, Cloudflare Tunnel, and test `restic` backup/restore | `P2-01` to `P2-04` |
| **8–14** | Install `hotel_pms`, `restaurant_pos`, `executive_view` on staging; verify master data, tape chart, and POS smoke tests | `P3-01`, `P3-03` |

---

## 5. What Is Needed Next

### From the Human Lead
1. Create the GitHub repository, push the initial codebase, and enable PR branch protection.
2. Confirm exact Frappe/ERPNext/India Compliance pinned versions (`P0-03`).
3. Assign or confirm staging server hardware/VM access for `P2-01`.

### From the Client & Client Accountant
1. Complete the 19-item checklist in `docs/implementation-plan.md` §11 and the HRMS/ID/Commission decision tables.
2. **Accountant:** Confirm Option A vs. Option B for room-service revenue, GST/SAC codes, OTA receivable handling, e-invoicing applicability, and statutory payroll deductions (PF/ESI/PT).
3. Supply property branding (logo, photos, room rates, restaurant menu) and domain name for `site.config.json` and Cloudflare Tunnel.
