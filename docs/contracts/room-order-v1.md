# Room-Order Integration Contract (`v1`)

**Direction:** `restaurant_pos` -> `hotel_pms.public_api` (strictly one-way).
**Transport:** Direct Python call via `hotel_pms.public_api` on the shared Frappe site (designed to be swappable to HTTP later).
**Reliability:** Non-blocking on POS (`frappe.enqueue` with exponential backoff), idempotency key per order, version number monotonic guard, and `Integration Log` tracking.

---

## Functions

### 1. `get_inhouse_rooms()`
- **Purpose:** Return currently occupied rooms for room-service selection.
- **Input:** None.
- **Output:** List of `{ "room_number": str, "guest_display_name": str }`.
- **Privacy rule:** Only occupied rooms are returned; no phone, email, address, or ID details are exposed.

### 2. `post_room_charge(payload)`
- **Purpose:** Post a room-service `Table Order` as a read-only `Folio Charge` on the guest's open `Folio`.
- **Input:**
  - `idempotency_key` (str, required): unique key per order (e.g. `POS-{order_id}`)
  - `order_id` (str, required)
  - `room_number` (str, required)
  - `items` (list[dict], required): `[{ "item_code", "item_name", "qty", "rate", "amount" }]`
  - `net_amount` (float/Decimal, required)
  - `tax_amount` (float/Decimal, required)
  - `order_time` (str ISO-8601, required)
  - `status` (str, required): `Placed | Preparing | Served | Void`
  - `version` (int, default `1`): monotonic version for out-of-order protection
- **Output:** `{ "status": "created" | "duplicate", "folio_charge_id": str }`
- **Errors:** Raises/returns rejection if `room_number` is not currently in-house or has no open `Folio`.

### 3. `update_room_charge_status(idempotency_key, status, version=1)`
- **Purpose:** Update kitchen/service status or reverse (`Void`) a previously posted `Folio Charge`.
- **Input:**
  - `idempotency_key` (str, required)
  - `status` (str, required): `Placed | Preparing | Served | Void`
  - `version` (int, required): ignored if `version <= current_version`
- **Output:** `{ "status": "updated" | "ignored_stale" | "voided", "folio_charge_id": str }`
- **Behaviour:** `Void` marks the `Folio Charge` voided/reversed and recalculates `Folio` totals.
