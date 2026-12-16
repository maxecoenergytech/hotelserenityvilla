# Hotel & Restaurant ERP Portal

## Implementation Plan & Design Layout

**Prepared for:** \[Client name\]\
**Prepared by:** Max Eco Energy and Tech (Proprietor: Mr. Tomal Roy)\
**Version:** 1.5 (Draft for client review. Build starts only after client approval)\
**Date:** December 15, 2026

---

## 1. Purpose of this document

This document describes how we propose to build and deliver a combined **Hotel, Restaurant, Executive and HR management system (ERP)**. It covers the overall design, the website layout, the modules, the user roles, the reports, the security approach and the delivery plan.

Please review it and tell us what is **missing, wrong or different** from your needs. We will update the plan accordingly before any build work starts. Section 11 is a checklist to make that review easy.

---

## 2. Requirement summary (our understanding)

1. A public **website** hosted on GitHub Pages, showing the property, rooms, restaurant menu and contact details.
2. From this website, users can open a **portal** (ERP/CRM) where all hotel and restaurant activities are carried out.
3. The **main data stays on the client's local server**. No business data is stored on GitHub.
4. The website shows **basic data and summary reports** to authorised users.
5. Detailed operations (bookings, billing, orders, stock, accounts) are done inside the portal.

6) **Guest registration:** at check-in the guest's name, phone, email, postal address, number of guests and ID proof photos are captured, stored only on the local server, and can be browsed by authorised staff (see Section 4.5).

7. **Separate packages:** Hotel management and Restaurant management are two separate packages with different operations, shown together on one dashboard. The only connection is that room-service orders from the restaurant appear, view-only, on the guest's record at reception (see Section 3). The hotel and restaurant are one business with one set of accounts, so all transactions are connected in the accounts, while each team operates and reports separately.

8) **Four modules:** the ERP package has four modules: Hotel management, Restaurant management, an Executive dashboard where the owner can check everything from one place, and HRMS for employee management.

---

## 3. Proposed solution overview

| Layer | What it is | Where it runs |
| --- | --- | --- |
| Public website | Static pages: home, rooms, menu, gallery, contact, portal login page, reports page | GitHub Pages |
| Portal (ERP) | ERPNext with Hotel, Restaurant, Executive dashboard and HRMS modules, accounting, inventory, GST | Client's local server |
| Secure connection | Encrypted tunnel from the internet to the local server, with no router ports opened | Between GitHub site and local server |
| Data and backups | Database on the local server, with nightly offsite backups | Local server plus cloud storage |

### Architecture

```
Guests / Staff / Managers
          |  (HTTPS)
          v
GitHub Pages website  (public info, login page, reports page)
          |  (HTTPS, read-only API after login)
          v
Secure tunnel / reverse proxy
          |
          v
LOCAL SERVER
  - ERPNext: hotel, restaurant, accounts, stock, HR
  - Database and backups
```

**Key principle:** GitHub hosts only the website pages. All guest, sales and financial data stays on the local server.

---

### The four modules and one dashboard

The system has four modules: Hotel management, Restaurant management, the Executive dashboard and HRMS. Hotel and Restaurant are separate packages. All four share one login and one dashboard, but their screens, staff, data and daily operation are independent. The only connection between the Hotel and Restaurant packages is the room-order link described below. The Executive dashboard and HRMS connect to them as set out under How the four modules connect.

**One dashboard, four modules**

| Dashboard tile | Opens | Visible to |
| --- | --- | --- |
| Hotel | Rooms, reservations, check-in and check-out, folios, housekeeping, guest ID documents | Hotel roles, Manager, Owner |
| Restaurant | POS, kitchen display, menu, tables, restaurant stock and sales | Restaurant roles, Manager, Owner |
| Executive dashboard | The owner view of everything: revenue, occupancy, restaurant sales, accounts, staff attendance and cost, with drill-down into each module | Owner and Executive roles only |
| HRMS | Employees, attendance, shifts, leave, payroll, employee documents | HR roles, department heads (own team only), Owner |

Each user sees only the tiles that match their role.

**What stays separate**

| Area | Hotel package | Restaurant package |
| --- | --- | --- |
| Staff and roles | Front desk, housekeeping | Waiter, kitchen, restaurant manager |
| Data | Guests, reservations, folios, ID proofs | Menu, tables, orders, recipes, restaurant stock |
| Reports | Occupancy, arrivals, folio outstanding | Item-wise sales, table and outlet sales |
| Revenue records | Room revenue | Restaurant revenue, kept under its own outlet |
| Settings and numbering | Own | Own |
| Accounts | Posts to the Hotel profit centre of the one company ledger | Posts to the Restaurant profit centre of the same ledger |

Guest personal details and ID proofs never leave the Hotel package.

**The room-order link (the only connection)**

1. The waiter chooses "Room service" and picks a room from a list of occupied rooms, which shows only the room number and guest name.
2. The restaurant prepares and serves the order as normal.
3. When the order is placed, the Restaurant package sends one message to the Hotel package with the room number, order number, items, amount, tax, time and status.
4. The Hotel package stores it as a read-only restaurant order line on that guest's folio.
5. Reception sees on the guest's stay screen how many restaurant orders the guest has placed, the items and amount of each, its status and the running total.
6. At check-out the amounts appear on the guest's single bill.

| Rule | Behaviour |
| --- | --- |
| Direction | Restaurant sends to Hotel. The Hotel package never reads or changes restaurant data. |
| Reception rights | View only. Reception cannot edit, cancel or discount a restaurant order. |
| Corrections | Voids and changes are made in the Restaurant package and update the folio line automatically. |
| Restaurant rights | Sees only room number and guest name for occupied rooms, and no other guest data. |
| Guest not in house | A room-service order is refused and must be paid at the restaurant. |
| Hotel package unavailable | Orders are queued and sent when it is back, so none are lost. |

**Confirmed:** the hotel and restaurant are one business. The system keeps one company and one set of accounts, with the Hotel and the Restaurant each as a separate profit centre. Each team works and reports on its own operations, while every transaction, including room-service charges settled at check-out, flows into the same accounts, so the owner sees the combined position.

**Executive dashboard (owner view)**

The Executive dashboard is where the owner checks the whole business from one screen. It is read-only: it shows figures from the other modules, and nothing is entered or edited here.

- Revenue today and this month, split into rooms and restaurant
- Occupancy, arrivals and departures, guests in house
- Restaurant bills, orders and top-selling items
- Accounts position: money received, outstanding folios, payables, GST summary
- Staff today: headcount, attendance, leave, and staff cost for each team
- Alerts: low stock, large outstanding bills, absent staff
- Any date or date range, with a click-through from each figure to the detail in the Hotel, Restaurant or HRMS module (where the user has permission)

Access is for the Owner and Executive roles only, with two-factor authentication recommended.

**HRMS (employee management)**

HRMS manages the staff of the whole business in one place, with all data kept on the local server.

- Employee records: personal details, department, designation, joining date, bank details, emergency contact
- Employee documents and ID proofs, stored privately
- Departments such as Front Desk, Housekeeping, Restaurant, Kitchen and Accounts
- Shifts and duty roster, and attendance (manual entry or a device, to be confirmed)
- Leave and holiday management with approvals
- Payroll: salary structure, overtime, advances, deductions and payslips, with statutory items such as PF, ESI and professional tax where applicable (to be confirmed with the accountant)
- Staff cost posted to the Hotel or Restaurant profit centre

Only HR roles and the Owner see salaries and personal documents. Department heads see the attendance and leave of their own team. Hotel and restaurant staff do not see other employees pay.

**How the four modules connect**

| From | To | What flows |
| --- | --- | --- |
| Restaurant | Hotel | Room-service orders, view-only on the guest folio |
| Hotel, Restaurant and HRMS | Executive dashboard | Summary figures and drill-down, read-only |
| HRMS | Accounts | Payroll cost for each team (Hotel or Restaurant profit centre) |
| HRMS | Hotel and Restaurant | Staff names, roles and shifts only, with no salary or personal data |

**Client decisions for HRMS**

| Decision | Client choice |
| --- | --- |
| Number of employees |  |
| Payroll run inside the system, and which statutory deductions apply |  |
| Attendance method: manual, biometric device or mobile |  |
| Shift pattern for each team |  |
| Who approves leave |  |

## 4. Functional scope

### 4.1 Hotel management

- Room types, rooms and rate plans (seasonal and weekend rates)
- Reservations with a visual availability calendar (tape chart)
- Check-in, check-out, room changes and stay extension
- Guest profiles and stay history
- Guest folio: room charges, restaurant charges received view-only from the Restaurant package, extras, advances, discounts, split payments
- Housekeeping tasks and maintenance requests
- Night audit (daily close)

### 4.2 Restaurant management

- Table map, dine-in, takeaway and room service
- Menu with categories, variants and modifiers
- Kitchen order tickets (KOT) and kitchen display
- Table transfer, merge and bill split
- Room-service orders charged to the guest's room (the only link to the Hotel package)
- Recipes linked to stock, so ingredients are deducted on sale (optional)

### 4.3 Back-office (ERP)

- Accounting with GST invoices and payment tracking
- Inventory and kitchen stores
- Purchasing and suppliers
- HRMS module (employees, attendance, shifts, leave, payroll) and the Executive dashboard for the owner, see Section 3
- Customer database and feedback (basic)

### 4.4 Public website

- Home, rooms, restaurant menu, gallery, about and contact
- Enquiry/booking request form that creates a record in the portal
- Login page with clear entry points for staff, managers and guests
- Reports page (authorised users only)

---

### 4.5 Guest registration and ID proof management

Guest details and ID proof images are captured at check-in and stored only on the client's local server. Nothing from this section is placed on the GitHub website.

**Where each item is stored**

| Data | Stored as | Location |
| --- | --- | --- |
| Name, phone, email, postal address | Guest profile linked to the ERPNext Customer record | Local server database |
| Number of guests, dates, room | Reservation and Guest Stay record | Local server database |
| ID proof photos and scans | Private file attachments on the Guest ID Document record | Local server private files folder, not reachable without login |
| ID number | Encrypted field, shown masked (last 4 digits) | Local server database |
| Backups | Encrypted nightly backup plus an offsite copy | Local server and cloud storage |

**Details captured at check-in**

| Field | Notes |
| --- | --- |
| Guest name | Title, first and last name |
| Phone and email | Phone is the main search key for returning guests |
| Postal address | Street, city, state, PIN code, country |
| Number of guests | Adults and children, with optional names of additional guests |
| ID type and number | For example Aadhaar, passport, driving licence, voter ID (list to be confirmed) |
| ID photo | Front and back images, uploaded at check-in |
| ID expiry | For passport and visa |
| Foreign guests | Nationality, passport, visa and arrival details |
| Guest photo | Optional |
| Consent and signature | Tick box and on-screen or printed signature |

**Check-in flow**

1. Front desk searches by phone or name. A returning guest's profile is reused.
2. Front desk confirms or enters the details and the number of guests.
3. The ID proof is uploaded from a scanner, a phone or tablet camera, or a file on the computer.
4. The guest ticks the consent box and signs.
5. The system saves everything to the guest record, links it to the stay and prints the registration card.

**Registration screen layout**

```
+----------------------------------------------------------+
| Guest Check-in                          Room: [ 203 ]     |
+----------------------------------------------------------+
| Search: [ phone or name ........ ]  [Find returning guest]|
+----------------------------------------------------------+
| Name: [____________]   Phone: [____________]              |
| Email: [___________]   Guests: Adults [_] Children [_]    |
| Address: [______________________________________]        |
| City: [______]  State: [______]  PIN: [______]  Country [_]|
+----------------------------------------------------------+
| ID proof                                                 |
| Type: [ v ]  Number: [__________]  Expiry: [__________]  |
| [ Scan ] [ Use camera ] [ Upload file ]                  |
| +--------------+  +--------------+                        |
| |  ID front    |  |  ID back     |   (thumbnails)         |
| +--------------+  +--------------+                        |
+----------------------------------------------------------+
| [x] Guest consents to data storage     Signature: [____] |
|                         [ Save and check in ]            |
+----------------------------------------------------------+
```

**Browsable ID document library**

A "Guest Documents" page in the portal lets authorised staff browse and search all stored ID proofs. Users can search by name, phone, room, date range or the last 4 digits of the ID number, filter by ID type, view thumbnails, open the full image and upload a missing document. Every view and download is recorded in an access log.

| Role | Access to ID documents |
| --- | --- |
| Front desk | Upload and view for in-house and recent guests |
| Manager / Owner | View all, download and delete |
| Accountant, housekeeping, waiter, kitchen | No access |

**Protection of ID data**

- ID files are private: they open only for logged-in users with permission.
- ID numbers are encrypted in the database and masked on screen.
- The server disk and the backups are encrypted.
- File type and size limits apply to uploads.
- Who viewed or downloaded a document, and when, is logged.
- No ID data or images are ever sent to the GitHub website.

**Privacy and legal points to confirm**

The system supports guest consent, masked ID numbers and a retention period after which ID images are deleted or archived. Rules on collecting and storing ID copies, including Aadhaar copies, data-protection law and reporting of foreign guests to the authorities, change over time and vary by state. The client should confirm the current requirements with a legal advisor before go-live.

**Client decisions needed**

| Decision | Client's choice |
| --- | --- |
| ID types accepted |  |
| Capture method: scanner, camera or file upload |  |
| Retention period for ID images |  |
| Staff who may view ID images |  |
| Foreign guest reporting needed |  |
| Guest photo capture needed |  |

### 4.6 Booking source, agents and commission

Every booking records where it came from. This shows which channel brings business, and lets the business give the right discount to an agent or pay the right commission to an agent or salesperson.

**Booking source (required on every booking)**

| Category | Source | Extra details captured |
| --- | --- | --- |
| Online | Hotel website, MakeMyTrip, Goibibo, Yatra, Booking.com, Agoda, Expedia, Airbnb, other (the list can be edited by the manager) | Platform booking reference, and who collected the payment (the guest or the platform) |
| Offline | Walk-in | None |
| Offline | Phone or email | Staff member who took the booking |
| Offline | Travel agent | Agent name, agency name, agent voucher number |
| Offline | Salesperson or referral | Salesperson name, or the name of the person who referred the guest |
| Offline | Company or corporate | Company name and contract rate |

Each booking also records the **traveller name** (the guest who will stay) and **booked by** (the guest, an agent or a company), so a booking made by an agent for a traveller is clear.

**How discounts and commission work**

1. Reception picks the booking source. The system fills in the agreed discount or commission for that agent, salesperson or platform.
2. A change beyond the allowed limit needs manager approval.
3. A discount appears as its own line on the guest invoice.
4. Commission is worked out when the guest checks out, and cancelled or no-show bookings earn none.
5. The accountant approves the commission and pays it, and the entry moves from Accrued to Approved to Paid.

| Item | Behaviour |
| --- | --- |
| Rules | Set for each agent, salesperson or platform as a percentage or a fixed amount. Only the manager can change them |
| Discount | Reduces the price. A limit applies for each source, and approval is needed above it |
| Commission | Paid to the partner. Counted on room charges only, unless the client decides otherwise |
| Online platforms | Some platforms collect payment and pay the hotel later, after taking their commission. The accountant confirms how this is recorded |
| Old bookings | A later rule change does not alter bookings that were already made |

**Sample booking screen layout**

```
+----------------------------------------------------------+
| New booking                                              |
| Traveller name: [____________]  Phone: [_____________]   |
| Booked by: (o) Traveller  ( ) Agent  ( ) Company          |
| Check-in: [______]  Check-out: [______]  Room type: [ v ] |
+----------------------------------------------------------+
| Booking source (required)                                |
| Category: (o) Online  ( ) Offline                        |
| Source:   [ MakeMyTrip v ]                               |
| Platform booking ID: [__________]                        |
| Payment collected by: [ Platform v ]                     |
+----------------------------------------------------------+
| Offline only: agent or salesperson                       |
| Agent name: [________]  Agency: [________]               |
| Salesperson or referred by: [________]                   |
| Agreed discount or commission: 10 percent (from rule)    |
+----------------------------------------------------------+
```

**Reports**

- Bookings and revenue by category (online or offline) and by each platform
- Bookings and revenue by agent and by salesperson
- Discount given, and commission payable and paid, for each partner
- Cancellations and no-shows by source
- Revenue by source on the Executive dashboard

**Who can do what**

| Role | Access |
| --- | --- |
| Front desk | Choose the source and enter agent details when booking |
| Manager | Edit sources and rules, approve overrides |
| Accountant | Approve and pay commission |
| Owner | View the source reports and dashboard |

**Client decisions needed**

| Decision | Client choice |
| --- | --- |
| Online platforms the hotel uses |  |
| Commission or discount basis: percentage or fixed amount |  |
| Applies to room charges only, or to food and extras too |  |
| When commission is paid: after check-out, after payment is received, or monthly |  |
| Approval limit for discounts |  |
| Internal salespeople, outside referrers, or both |  |
| How each platform pays the hotel (guest pays hotel, or platform pays net) |  |

## 5. Website design layout

### 5.1 Sitemap

```
Home
 |-- Rooms
 |-- Restaurant (menu and hours)
 |-- Gallery
 |-- About and Contact (map, call, WhatsApp, enquiry form)
 |-- Portal Login
 |     |-- Staff login
 |     |-- Manager dashboard
 |     |-- Guest portal
 |     |-- Restaurant POS
 |-- Reports (after login)
 |-- Privacy Policy and Terms
```

### 5.2 Home page layout

```
+----------------------------------------------------------+
|  LOGO        Rooms  Restaurant  Gallery  Contact  [Login] |
+----------------------------------------------------------+
|                                                          |
|            HERO IMAGE + headline                         |
|            [ Book / Enquire ]   [ View Menu ]            |
|                                                          |
+----------------------------------------------------------+
|  Highlights:  Rooms | Restaurant | Events | Location     |
+----------------------------------------------------------+
|  Featured rooms:  [photo][photo][photo]  "from Rs. ___"   |
+----------------------------------------------------------+
|  Restaurant teaser:  photo + short text + [Full menu]     |
+----------------------------------------------------------+
|  Guest reviews                                           |
+----------------------------------------------------------+
|  Map  |  Address, phone, WhatsApp  |  Enquiry form       |
+----------------------------------------------------------+
|  Footer: links, social, policies                         |
+----------------------------------------------------------+
```

### 5.3 Portal login page layout

```
+----------------------------------------------------------+
|                    Portal Access                         |
+----------------------------------------------------------+
|  [ Staff Login ]  [ Manager Dashboard ]                  |
|  [ Guest Portal ] [ Restaurant POS    ]                  |
+----------------------------------------------------------+
|  Having trouble logging in?  Help and contact            |
+----------------------------------------------------------+
```

Each button opens the portal page for that audience in a new tab. Login and passwords are handled by the portal, never by the website.

### 5.4 Reports page layout (authorised users)

```
+----------------------------------------------------------+
| Reports      Date range: [ From ] [ To ]                 |
+----------------------------------------------------------+
| [Occupancy %]  [Revenue today]  [Open orders] [Arrivals] |
+----------------------------------------------------------+
| Revenue trend chart          |  Room status summary      |
+----------------------------------------------------------+
| Restaurant sales by item     |  Outstanding folios       |
+----------------------------------------------------------+
| Open full reports in portal  ->                          |
+----------------------------------------------------------+
```

### 5.5 Visual style

Warm and premium: soft neutral background, deep green accent, serif headings with clean body text, large photography, generous spacing. Mobile-first, with light and dark modes and accessible colour contrast.

---

## 6. User roles and access

| Role | Can access |
| --- | --- |
| Public visitor | Website pages, menu, enquiry form |
| Guest | Own bookings and invoices (if enabled) |
| Front desk | Reservations, check-in/out, folios |
| Waiter / kitchen | POS, KOT, kitchen display |
| Housekeeping | Room status and cleaning tasks |
| Accountant | Invoices, payments, GST and ledgers |
| HR manager | HRMS: employees, attendance, leave, payroll |
| Department head | Attendance and leave approvals for own team only |
| Manager / Owner | Everything, plus dashboards and reports |
| Owner / Executive | Executive dashboard: all modules at a glance, read-only, with drill-down |

Access is controlled by the portal's role-based permissions. Two-factor authentication is recommended for managers and owners.

Hotel roles see only the Hotel package, and restaurant roles see only the Restaurant package. Only the Manager and Owner roles see both on the dashboard. Salaries and employee records are visible only to HR roles and the Owner.

---

## 7. Reports

**Shown on the website (summary view):**

- Occupancy and room status
- Today's arrivals and departures
- Daily and monthly revenue
- Restaurant sales by item
- Outstanding folios
- GST summary

**Available inside the portal (detailed):** occupancy and ADR/RevPAR, outlet-wise and staff-wise sales, housekeeping status, stock and purchase reports, accounts statements.

**Daily activity reports by team (any date or date range)**

| Team | What it shows for the chosen date |
| --- | --- |
| Restaurant team | Number of bills, bills by type (dine-in, takeaway, room service), number of orders for in-house guests, items cooking or served, sales total |
| Hotel team | Arrivals, departures, guests in house, and the restaurant orders placed from each guest's room (count and amount) |
| Owner and Manager | Both teams side by side, with combined revenue, staff attendance and cost, and the combined accounts position |

**HR reports (HRMS module, HR roles only):** headcount by department, daily attendance, leave balances, payroll register and staff cost for each team.

*The five reports you consider most important should be confirmed in Section 11.*

---

## 8. Data and security approach

- **Data location:** all operational data stays on the local server. Nothing sensitive is stored on GitHub.
- **Website access to data:** through a limited, **read-only** connection, and only after login.
- **Secure connection:** an encrypted tunnel (Cloudflare Tunnel recommended) so no ports are opened on the office router. A VPN is an alternative for staff-only access.
- **Protection:** HTTPS everywhere, firewall, rate limiting, strong passwords, role permissions and activity logs.
- **Backups:** nightly backups with an offsite copy, and a tested restore procedure.
- **Rule:** no guest or financial data is ever committed to GitHub.

---

## 9. Local server and infrastructure requirements

The client should provide:

- A dedicated server or PC (specifications will be confirmed after user count is known)
- A **UPS** for power cuts
- A **stable internet connection** (a backup connection is recommended)
- Offsite or cloud storage for backups
- A domain name for the website and portal address

**Important:** because data is hosted locally, the portal is only available when the server and internet are running. We recommend monitoring and a simple recovery plan.

---

## 10. Implementation plan

*Durations are indicative and will be confirmed after requirements are signed off.*

| Phase | Activities | Indicative time |
| --- | --- | --- |
| 1. Discovery and sign-off | Review this document, confirm requirements, users and reports | 1 week |
| 2. Server and connection | Install ERPNext, set up database, backups, secure tunnel | 1 to 2 weeks |
| 3. Hotel and restaurant setup | Hotel package: rooms, rates, taxes, roles, workflows, guest registration and ID document library. Restaurant package: menu, tables, taxes, roles, workflows, kitchen flow | 2 to 3 weeks |
| 3b. Room-order link | Build and test the single restaurant-to-hotel connection, with the read-only restaurant orders view for reception | 1 week |
| 3c. HRMS module | Employee records, departments, shifts, attendance, leave, payroll and statutory settings | 2 weeks |
| 4. Website | Design and build pages, portal login page, enquiry form | 2 weeks |
| 5. Reports | Executive dashboard module and the read-only reports connection for the website | 2 weeks |
| 6. Testing and security review | End-to-end tests, permission checks, backup restore test | 1 week |
| 7. Training and go-live | Staff training, data migration, launch and support period | 1 week |

### Deliverables

- Configured ERPNext portal for hotel and restaurant, including guest registration and the ID document library, plus the Executive dashboard and HRMS modules
- Public website on GitHub Pages
- Reports pages
- Secure connection setup
- Backup and recovery procedure
- User guide and staff training
- Technical documentation

---

## 11. Client verification checklist

Please mark each item as **Confirmed**, **Change needed** or **Not needed**, and add comments.

| # | Item | Status | Comments |
| --- | --- | --- | --- |
| 1 | Hotel modules in Section 4.1 meet our needs |  |  |
| 2 | Restaurant modules in Section 4.2 meet our needs |  |  |
| 3 | Back-office scope in Section 4.3 is correct |  |  |
| 4 | Website pages and layout in Section 5 are acceptable |  |  |
| 5 | User roles in Section 6 match our staff structure |  |  |
| 6 | Top 5 reports we want on the website: \_\_\_\_\_\_\_\_\_\_\_\_\_\_ |  |  |
| 7 | Number of staff users: \_\_\_\_\_\_ ; guests need login? Yes / No |  |  |
| 8 | Number of rooms: \_\_\_\_\_\_ ; restaurant outlets: \_\_\_\_\_\_ |  |  |
| 9 | GST and invoice format requirements |  |  |
| 10 | Local server, UPS and internet are available |  |  |
| 11 | Access method: Cloudflare Tunnel / VPN / other |  |  |
| 12 | Branding (logo, colours, photos) will be supplied |  |  |
| 13 | Languages needed on the website |  |  |
| 14 | Any integrations needed (payment, WhatsApp, booking sites) |  |  |
| 15 | Guest registration and ID proof design in Section 4.5 meets our needs, and its decisions table is completed |  |  |
| 16 | Separate Hotel and Restaurant packages on one dashboard, with the room-order link in Section 3, meet our needs |  |  |
| 17 | One business with one set of accounts, and separate daily reports for the hotel and restaurant teams (Sections 3 and 7), meet our needs |  |  |
| 18 | The four modules (Hotel, Restaurant, Executive dashboard, HRMS) and the HRMS decisions in Section 3 meet our needs |  |  |
| 19 | Booking source, agent and commission handling in Section 4.6 meets our needs, and its decisions table is completed |  |  |

---

## 12. Assumptions and exclusions

**Assumptions**

- The client supplies content, photos, menu and rate information.
- The portal runs on ERPNext, with existing community or custom hospitality features reviewed and chosen before the build.
- Indian GST rules apply, with final tax settings confirmed by the client's accountant.

**Not included unless agreed**

- Online payment gateway and channel manager (OTA) integrations
- Mobile apps
- Hardware (servers, printers, POS terminals)
- Data migration beyond the agreed scope

---

## 13. Next steps

1. The client reviews this document and completes the checklist in Section 11.
2. We update the plan and layout based on the feedback.
3. The client signs off the final requirement version.
4. Build begins in the phases listed in Section 10.

---

**Client sign-off**

Name: \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_  Signature: \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_  Date: \_\_\_\_\_\_\_\_\_\_\_\_
