# Technical Architecture and Delivery Design

## Hotel, Restaurant, Executive and HRMS ERP on ERPNext

**Prepared by:** Solution architect (internal)\
**Audience:** Developers and the project lead\
**Version:** 1.0 draft\
**Date:** December 15, 2026\
**Status:** For review. No build starts until the client approves the requirements document.

---

## 1. Overview and key decisions

This document turns the approved-for-review requirements into a technical design. It covers the architecture, the data model, integrations, security, infrastructure and the developer roadmap.

| ID | Decision | Why |
| --- | --- | --- |
| D1 | Use ERPNext as the base and never edit core files | Upgrades stay possible, and accounting, stock and GST come ready-made |
| D2 | Custom Frappe apps: `hotel_pms`, `restaurant_pos`, `executive_view`. HRMS uses the maintained Frappe HR app | Clear boundaries, and no need to rebuild HR |
| D3 | One site, one database, one company | One set of accounts and simple backups |
| D4 | Hotel and Restaurant are separate cost centres (profit centres) | Separate profit views inside one ledger |
| D5 | Dependency is one-way: `restaurant_pos` calls `hotel_pms`, never the reverse | Hotel stays independent, and the link stays the only connection |
| D6 | Authenticated reports are shown inside the portal domain, and the GitHub site only links to them | Avoids cross-site login, cookie and token risks |
| D7 | Access path is Cloudflare Tunnel or a VPN | No open inbound ports. Final choice is the client's |
| D8 | Money uses Frappe currency fields and precision-safe helpers, never plain float arithmetic | Billing accuracy |

---

## 2. System architecture

```
 Public visitors          Staff / Manager / Owner
        |                          |
        v                          v
 GitHub Pages site          Browser or tablet (LAN or remote)
 (static, no data)                 |
        |  links only              | HTTPS
        +------------+-------------+
                     v
      Cloudflare Tunnel or VPN (no open inbound ports)
                     v
 +----------------------------------------------------+
 | LOCAL SERVER                                       |
 |  Reverse proxy -> Frappe web workers               |
 |  Background workers + scheduler + realtime service |
 |  Redis (cache and queues)                          |
 |  Apps on ONE site:                                 |
 |    ERPNext core | Frappe HR | India GST app        |
 |    hotel_pms | restaurant_pos | executive_view     |
 |  MariaDB   |   private files folder                |
 +----------------------------------------------------+
        | nightly                    |
        v                            v
  Encrypted offsite backup     Monitoring and alerts
```

| Layer | Technology | Role |
| --- | --- | --- |
| Public website | Static site (Astro and Tailwind) on GitHub Pages | Rooms, menu, contact, links to the portal |
| Access | Cloudflare Tunnel with access policies, or VPN | Secure path to the local server |
| Application | Frappe and ERPNext, custom apps | All business logic and screens |
| Data | MariaDB, Redis, private file storage | Records, queues, ID documents |
| Operations | Docker or bench, backup scripts, monitoring | Run, recover, observe |

The Frappe and ERPNext version is pinned at project start to the latest stable release, after checking that every app we need supports it.

---

## 3. Module design

| Module | App | Owns | Reads from |
| --- | --- | --- | --- |
| Hotel | `hotel_pms` | Rooms, rates, reservations, guest stay, ID documents, folio, housekeeping, night audit | ERPNext Customer, Item, tax templates. Employee names for task assignment |
| Restaurant | `restaurant_pos` | Outlets, tables, orders, KOT, kitchen display, recipes link | ERPNext Item, BOM, Warehouse. In-house room list from the hotel (limited) |
| Executive | `executive_view` | Read-only dashboards, number cards, daily snapshots | Ledger and summary functions of the other modules |
| HRMS | Frappe HR | Employees, shifts, attendance, leave, payroll | Cost centres |

**Boundary rules**

- A module exposes one public module (`hotel_pms.public_api`) and other modules may import only that. Nothing else crosses a boundary.
- Hotel code never imports restaurant code.
- The Executive app never writes to other modules. It reads through summary functions and standard reports.
- Permissions are set per DocType and role, so a restaurant user cannot open a hotel screen even by typing its address.

---

## 4. Data model

### 4.1 Entity relationships

```
Customer 1--* Guest Stay *--1 Reservation *--1 Room *--1 Room Type
               |
               +--* Guest ID Document (private files, encrypted ID number)
               +--1 Folio 1--* Folio Charge (room, restaurant, extra, advance)
                      |
                      +--0..1 Sales Invoice (at check-out) 1--* Payment Entry

Restaurant Outlet 1--* Table 1--* Table Order 1--* Order Item *--1 Item (with BOM)
Table Order 1--* KOT
Table Order (room type) ---- one-way ----> Folio Charge in hotel_pms

Employee --- Attendance, Shift, Salary Slip --- Cost Center (Hotel or Restaurant)
```

### 4.2 Hotel DocTypes

| DocType | Purpose | Key fields and rules |
| --- | --- | --- |
| Room Type | Category and base price | Name, capacity, amenities, SAC code, base rate |
| Room | A physical room | Room number, type, floor, status (Available, Occupied, Dirty, Cleaning, Out of Order) |
| Rate Plan | Seasonal and weekend pricing | Room type, valid dates, weekday rate, weekend rate |
| Reservation | A booking | Guest, room type, room, check-in, check-out, status, adults, children, booking source (required), booking partner, salesperson, traveller name, booked-by, external reference, applied discount or commission rule, advance. Rule: no overlapping active bookings on one room, checked inside a locked transaction |
| Guest Stay | The actual stay | Reservation, actual times, registration data, consent flag, signature |
| Guest ID Document | ID proof | ID type, ID number (encrypted field), last 4 digits (searchable), front and back images (private), expiry, verified by, retention date |
| Folio | Running bill | Stay, status (Open or Closed), totals |
| Folio Charge | One bill line | Charge type (Room, Restaurant, Extra, Advance, Discount), description, amount, tax, source system, source reference, unique idempotency key |
| Housekeeping Task, Maintenance Request | Room upkeep | Room, assignee, status, checklist, photo |
| Night Audit | Daily close | Business date, postings made, lock flag |
| Booking Source | Master list of booking channels | Category (Online or Offline), name, collection model (Guest pays hotel, or Platform collects), default discount and commission rates, active flag. Editable by the Hotel Manager only |
| Commission Entry | Commission or incentive owed for one reservation | Reservation, partner or salesperson, basis amount, rate, amount, status (Accrued, Approved, Paid), payment reference. No entry for cancelled or no-show bookings |

### 4.3 Restaurant DocTypes

| DocType | Purpose | Key fields and rules |
| --- | --- | --- |
| Restaurant Outlet | Outlet setup | Cost centre, kitchen warehouse, tax template |
| Table | Seating | Number, area, capacity, status |
| Table Order | An order | Type (Dine-in, Takeaway, Room), table, room number, status, totals, payment mode, hotel sync status. Rule: Room type only for rooms in the in-house list at order time |
| Order Item | Order lines | Item, quantity, rate, modifiers, kitchen status |
| KOT, Kitchen Station | Kitchen routing | Order, station, status (New, Preparing, Ready, Served) |

### 4.4 Integration and executive records

| DocType | Purpose |
| --- | --- |
| Integration Log | Event id, direction, payload hash, status, retry count, error |
| Executive Snapshot | Date and a JSON of daily metrics, written nightly for fast history charts |

### 4.5 Native ERPNext objects reused

Customer, Item, Item Price, BOM, Warehouse, Stock Entry, Material Request, Sales Invoice, Payment Entry, Mode of Payment, Cost Center, tax templates, Employee, Attendance, Shift, Leave, Salary Slip and Payroll Entry.

### 4.6 Accounting design

At check-out the Hotel app creates one Sales Invoice for the guest. Room lines carry the Hotel cost centre and room income account. Restaurant lines carry the Restaurant cost centre and restaurant income account. One bill reaches the guest, while the ledger still shows each side separately.

Two options for when restaurant revenue is recognised:

- **Option A (recommended):** recognise it at check-out on the single invoice. Simple and audit-friendly. Restaurant daily sales reports read from Table Orders, so the team still sees the day's numbers.
- **Option B:** accrue at order time with a journal entry and settle at check-out. More accurate by day, but more complex.

The client's accountant should confirm the option before build.

---

### 4.7 Booking source, partners and commission

**Principle:** every reservation records its source, discount and commission rules are data that the manager can edit (never hard-coded), and native ERPNext objects are reused where they fit.

| Need | Design |
| --- | --- |
| Channel list | `Booking Source` master with category, name, collection model and default rates |
| Agents, agencies, online platforms, corporate clients | ERPNext Sales Partner, one record for each partner, with a commission rate |
| Internal salespeople and referrers | ERPNext Sales Person linked to the Employee record. Outside referrers are Sales Partners |
| Capture on each booking | Reservation fields: booking source, booking partner, salesperson, traveller name, booked-by, external reference, applied rule |
| Commission tracking | `Commission Entry` for each reservation and partner or salesperson, with a status |
| Invoice | The folio invoice shows the discount as its own line and carries the sales partner and commission fields. Confirm field names in the pinned version |

**Rules**

- Booking source is mandatory. Validation blocks saving a reservation without it.
- Rule order: the partner rule first, then the source default, then none. The rule that applied is stored on the reservation, so later rule changes never alter old bookings.
- A discount above the allowed limit needs Manager approval through a workflow.
- Commission is based on net room charges before tax. Restaurant and extras are excluded unless the client decides otherwise.
- Commission accrues when the Sales Invoice is submitted at check-out. Cancelled bookings and no-shows accrue nothing unless a retained fee applies. A credit note reverses the accrual.
- Settlement: the Accountant approves entries and pays through a Journal Entry or a Purchase Invoice to the partner as a supplier. The payment reference is stored on the Commission Entry.
- Online platforms: some platforms collect the payment and pay the hotel later, after commission. The Booking Source holds the collection model. When the platform collects, check-out settles the invoice against an OTA receivable account, and the remittance is reconciled later. The Accountant confirms the accounts.
- Permissions: reception creates bookings and picks sources, only the Manager edits rules and approves overrides, only the Accountant pays commission, and the Owner sees the reports.
- In the base package sources are entered by hand. A channel manager add-on can later fill the source and reference automatically.

**Reports**

- Bookings and revenue by category, platform, agent and salesperson
- Discount given, and commission payable and paid, for each partner
- Cancellations and no-shows by source
- Revenue by source on the Executive dashboard, included in the nightly Executive Snapshot

## 5. Integration design

### 5.1 Room-order sequence

```
Waiter (POS)        restaurant_pos         hotel_pms            Reception
   | choose Room service |                     |                     |
   |-------------------->| get_inhouse_rooms() |                     |
   |                     |-------------------->| room no, name only  |
   |<--------------------| list                |                     |
   | place order         |                     |                     |
   |-------------------->| save Table Order    |                     |
   |                     | post_room_charge()  |                     |
   |                     |-------------------->| create Folio Charge |
   |                     |<--------------------| ok or duplicate     |
   |                     |                     |-------------------->| sees order (view only)
   | void (manager)      | void via same key   |                     |
   |-------------------->|-------------------->| reverse the line    |
```

### 5.2 Contract (version 1)

| Function | Direction | Input | Output | Notes |
| --- | --- | --- | --- | --- |
| `get_inhouse_rooms` | Restaurant to Hotel | None | Room number and guest display name | Occupied rooms only, no other guest data |
| `post_room_charge` | Restaurant to Hotel | Idempotency key, order id, room, items, net, tax, time, status | Folio Charge id, or duplicate | Rejected if the room is not in house |
| `update_room_charge_status` | Restaurant to Hotel | Key, status (Placed, Preparing, Served, Void) | OK | Voids reverse the line |
| Room orders view | Inside Hotel UI | Guest stay | Folio Charges from the restaurant | Read-only for reception |

### 5.3 Reliability rules

- Because both apps run on one site, the call is a direct function call through `hotel_pms.public_api`. It can be replaced by an HTTP call later if the apps are ever split.
- The POS never waits on the hotel. The call is queued after the order is saved, with retries and increasing delays.
- Every message has a unique key, so a retry never creates a duplicate line.
- Each update carries a version number, so an older message cannot overwrite a newer one.
- Failed messages go to the Integration Log, and an alert fires after a set number of retries.
- The contract is versioned (`v1`) so it can change without breaking the other app.

### 5.4 Executive reporting

The Executive app reads through summary functions. Today's figures are live and cached for about a minute. History comes from the nightly Executive Snapshot. Drill-down opens the standard report in the owning module, subject to that user's permissions.

### 5.5 HRMS links

- Each employee has a payroll cost centre (Hotel or Restaurant), so salary cost lands in the right profit centre.
- Hotel and Restaurant screens get staff names, roles and shifts only, through a restricted read. Salary data is never exposed to them.

### 5.6 Website

- The site is static with one config file (`site.config.json`) for portal address and contact details.
- Enquiries post to a Web Form hosted on the portal domain by redirect. This avoids cross-origin settings and keeps keys out of the site.
- Authenticated reports open on the portal domain. If the client insists on reports inside the GitHub site, they need cross-site login, token handling and cross-origin settings, which weakens security. We recommend against it.

---

## 6. Security design

| Area | Design |
| --- | --- |
| Identity | Role-based access per module. User permissions restrict by outlet or branch. Two-factor authentication for Manager, Owner and HR. Session timeout and strong password rules |
| API access | Token-based, read-only roles for any report endpoint. The tunnel allows only the paths we choose |
| ID documents | Files stored private and served only through a permission-checked, logged endpoint. ID numbers use an encrypted field and show masked. Upload limits on type and size, with a malware scan |
| Data at rest | Server disk encryption and encrypted backups |
| Data in transit | HTTPS through the tunnel, HTTPS on the website |
| Audit | Change tracking on key DocTypes, a view log for ID files, and login history |
| Secrets | Held in environment configuration on the server only. Nothing in GitHub |
| Network | Firewall, no inbound ports, admin and server tools not reachable from the public hostname |
| Retention and consent | Consent tick at check-in, a retention date on each ID document, and a scheduled clean-up job. Legal rules to be confirmed by the client's advisor |

| Threat | Control |
| --- | --- |
| Stolen password | Two-factor for privileged roles, lockout and login alerts |
| Insider misuse (voids, discounts, ID viewing) | Approvals for sensitive actions, audit log, ID view log |
| Exposed server | Tunnel with no open ports, path allow-list, patching routine |
| Lost or damaged server | Encrypted offsite backups and a tested restore |
| Malicious upload | File type and size limits, malware scan, private storage |
| Leaked data through the website | The site holds no business data and shows no authenticated reports |

---

## 7. Infrastructure and operations

### 7.1 Environments

| Environment | Purpose | Data |
| --- | --- | --- |
| Development | Building and unit tests | Demo data |
| Staging | UAT and training, a copy of the production setup | Demo or masked data |
| Production | Live operation on the local server | Real data |

### 7.2 Sizing (indicative, to be confirmed by a load test)

A starting point for a small property is a server with 4 or more CPU cores, 16 GB of memory and a fast SSD of 500 GB or more, with a UPS. We size it properly once the staff count and peak POS usage are known.

### 7.3 Backup and recovery

| Item | Plan |
| --- | --- |
| Database and files | Nightly full backup, encrypted |
| Offsite copy | Sent to cloud storage after each backup |
| Retention | For example 30 daily and 12 monthly copies (client to confirm) |
| Restore test | Monthly on staging, with a written result |
| Targets | Recovery point within one day by default. Tighter if the client asks for more frequent database backups. Recovery time agreed in the support plan |

### 7.4 Monitoring

Uptime check, disk and memory alerts, backup success check, queue and error-log alerts, and a failed-integration alert. Alerts go to the support contact.

### 7.5 Delivery pipeline

1. Code in GitHub with pull requests and review.
2. Automated checks on every push: formatting, linting, unit tests.
3. Release to staging for UAT.
4. Take a backup, then apply to production with database migrations through patches.
5. A short smoke test and a rollback plan for every release.
6. The website deploys to GitHub Pages through GitHub Actions.

### 7.6 Resilience

UPS for power, a backup internet line, a standby machine for the Professional and Premium levels, and a written recovery runbook. Day-to-day work continues on the local network if internet drops.

---

## 8. Quality plan

| Area | What we test |
| --- | --- |
| Availability | No double booking, overlapping dates, room moves, extensions |
| Billing | Folio totals, GST splits, discounts, advances, split payments, rounding |
| Integration | Duplicate message ignored, retry after failure, void reverses the line, order refused for a room not in house |
| Permissions | Each role sees only its own screens and data. Reception cannot edit restaurant lines. Restaurant cannot see guest data. Salaries hidden from other roles |
| ID documents | Upload limits, private access, view logging, retention clean-up |
| Accounting | Entries always balance, cost centres correct, invoice matches folio |
| Performance | POS responsiveness at peak orders, dashboard load time |
| Recovery | Restore from backup on staging |

User acceptance scripts follow the guest journey: book, check in, order food, post to room, check out, pay, then confirm the ledger, stock and dashboard figures. Test data comes from a seed command.

---

## 9. Developer build roadmap

Phases match the client implementation plan.

| Phase | Build | Exit criteria | Time |
| --- | --- | --- | --- |
| 0. Foundation | Repository, environments, CI, app scaffolds, pinned versions, open decisions closed | Empty apps install on a fresh site and CI passes | During phase 1 |
| 1. Discovery and sign-off | Requirements confirmed, decisions in Section 10 resolved | Signed requirements | 1 week |
| 2. Server and connection | Install, tunnel or VPN, backups, monitoring, staging | Staging reachable, backup and restore proven | 1 to 2 weeks |
| 3. Hotel and Restaurant setup | Company, cost centres, GST templates, roles, workspaces. Hotel: rooms, rates, reservations with booking source and commission, tape chart, guest registration, ID library, folio, invoice, housekeeping, night audit. Restaurant: menu, tables, POS, KOT, kitchen display, recipes | Hotel and restaurant journeys pass UAT separately | 2 to 3 weeks |
| 3b. Room-order link | Contract v1, outbox and retries, reception orders view, voids | Link tests pass, including failure cases | 1 week |
| 3c. HRMS | Frappe HR setup, departments, shifts, attendance, leave, payroll, cost centres | Payroll run posts to the right cost centres | 2 weeks |
| 4. Website | Static site, config file, portal links, enquiry Web Form | Site deploys from GitHub, links work | 2 weeks |
| 5. Executive dashboard and reports | Summary functions, number cards, snapshots, daily activity reports, HR reports | Owner sees all modules, drill-down respects permissions | 2 weeks |
| 6. Testing and security review | Full test pass, permission review, load test, restore test | No open critical defects | 1 week |
| 7. Training and go-live | Training, data migration, cut-over, close support | Live with the client, sign-off | 1 week |

**Suggested build order inside phase 3 (hotel)**

1. Master data: room types, rooms, rate plans.
2. Reservations and the tape chart.
3. Guest registration and ID library.
4. Folio, check-out and the invoice.
5. Housekeeping and night audit.

**Definition of done for every feature**

- Permissions set and tested for each role
- Unit tests written and passing
- Patch included for any schema change
- Fixtures updated for roles and settings
- Seed data and documentation updated
- Reviewed and merged through a pull request

---

## 10. Open decisions and risks

| Decision or risk | Options | Recommendation |
| --- | --- | --- |
| Access method | Cloudflare Tunnel, VPN, public IP | Tunnel for the portal, VPN for staff-only extras |
| Revenue timing for room service | Option A or B (Section 4.6) | A, confirmed by the accountant |
| Reports on the GitHub site | Link to the portal, or embed through cross-site login | Link to the portal |
| POS during a server failure | Wait for recovery, or an offline billing queue | Start with recovery targets and a standby machine. Offline POS only if the client needs it |
| Attendance method | Manual, biometric device, mobile | Decide with the client in phase 1 |
| Payroll statutory support | Use Frappe HR as is, or add localisation | Check the current version against the client's PF, ESI and professional tax needs before promising |
| E-invoicing | Needed or not by turnover | Confirm with the accountant |
| Frappe version | Latest stable, or one release behind | Latest stable that every needed app supports |
| Code ownership and handover | Client owns, or licensed | Agree in the contract, with documentation handover |
| Single server | Single machine, or with a standby | Offer a standby as a package level |
| Discount and commission rules | Percentage or fixed amount, room charges only or more, payment timing, approval limits, how each platform pays the hotel | Keep rules as editable data, decide with the client in phase 1, and have the accountant confirm the online platform accounting |

---

## 11. Appendix: repository layout and conventions

```
hospitality-erp/
  apps/
    hotel_pms/          doctype/, page/ (tape chart), public_api.py, hooks.py
    restaurant_pos/     doctype/, page/ (POS, kitchen display), hooks.py
    executive_view/     reports/, number cards, snapshot job
  website/              static site for GitHub Pages
  infra/                deployment files, backup scripts, runbooks
  docs/                 architecture, contracts, user guides
```

- Python with type hints, formatting and linting with Ruff, and pre-commit checks
- Schema changes through patches, roles and workflows through fixtures
- No secrets in the repository, with an example environment file instead
- Whitelisted functions validate input and check permissions on every call
- Commit messages and pull requests link to the roadmap phase
- Contract changes go through a version bump and a note in `docs/`
