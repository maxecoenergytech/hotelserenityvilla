from __future__ import annotations

import json
import sys
from datetime import date
from decimal import Decimal
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
for app_dir in (
    ROOT / "apps" / "hotel_pms",
    ROOT / "apps" / "restaurant_pos",
    ROOT / "apps" / "executive_view",
):
    if str(app_dir) not in sys.path:
        sys.path.insert(0, str(app_dir))

from executive_view.services.admin_desk_service import (  # noqa: E402
    approve_pending_request,
    get_admin_desk_summary,
)
from executive_view.services.dashboard_service import get_executive_kpis  # noqa: E402
from hotel_pms import public_api  # noqa: E402
from hotel_pms.services.folio_service import InMemoryPMSStore  # noqa: E402
from hotel_pms.services.id_document_service import mask_id_number  # noqa: E402
from restaurant_pos.integrations.hotel_sync import (  # noqa: E402
    DefaultHotelPmsClient,
    HotelSyncService,
)
from restaurant_pos.services.pos_service import POSService  # noqa: E402


class _DecimalEncoder(json.JSONEncoder):
    def default(self, o: Any) -> Any:
        if isinstance(o, Decimal):
            return str(o)
        return super().default(o)


class DemoState:
    def __init__(self) -> None:
        self.pms_store = InMemoryPMSStore()
        public_api.set_store(self.pms_store)

        # Seed initial in-house guests matching PPT Slide 7
        self.stays: dict[str, dict[str, str]] = {
            "101": {"room": "101", "guest": "Mr. Rao", "folio": "FOL-101", "source": "Booking.com", "id_masked": mask_id_number("987654321101")[0]},
            "201": {"room": "201", "guest": "Ms. Dsouza", "folio": "FOL-201", "source": "Walk-in", "id_masked": mask_id_number("876543212201")[0]},
            "301": {"room": "301", "guest": "Mr. Mehta", "folio": "FOL-301", "source": "MakeMyTrip", "id_masked": mask_id_number("765432103301")[0]},
        }
        for stay in self.stays.values():
            self.pms_store.register_inhouse_stay(
                room_number=stay["room"],
                guest_display_name=stay["guest"],
                folio_id=stay["folio"],
            )

        self.sync_service = HotelSyncService(client=DefaultHotelPmsClient())
        self.pos = POSService(hotel_sync=self.sync_service)
        self.pending_approvals: list[dict[str, Any]] = [
            {"request_id": "APP-1", "request_type": "Discount", "title": "Discount ₹300, Room 201", "requested_by": "Front Desk", "amount": Decimal("300.00"), "status": "Pending"},
            {"request_id": "APP-2", "request_type": "Void order", "title": "Void order, Table 2, ₹180", "requested_by": "Waiter", "amount": Decimal("180.00"), "status": "Pending"},
            {"request_id": "APP-3", "request_type": "Leave", "title": "Leave request, Housekeeping", "requested_by": "Housekeeping", "amount": Decimal("0.00"), "status": "Pending"},
        ]

    def snapshot(self) -> dict[str, Any]:
        inhouse = public_api.get_inhouse_rooms()
        folios = {
            stay["room"]: self.pms_store.get_folio_charges(stay["folio"])
            for stay in self.stays.values()
        }
        orders = [
            {
                "name": o.name,
                "order_type": o.order_type,
                "table": o.table,
                "room_number": o.room_number,
                "status": o.status,
                "hotel_sync_status": o.hotel_sync_status,
                "net_total": f"{o.net_total:.2f}",
                "tax_total": f"{o.tax_total:.2f}",
                "grand_total": f"{o.grand_total:.2f}",
            }
            for o in self.pos.orders.values()
        ]
        restaurant_rev = sum(
            (Decimal(str(o.net_total)) for o in self.pos.orders.values() if o.status != "Void"),
            Decimal("34400.00"),
        )
        room_rev = Decimal("52000.00")

        state = self

        class _DemoSource:
            def get_hotel_summary(self, start_date: str, end_date: str) -> dict[str, Any]:
                return {
                    "room_revenue": room_rev,
                    "occupied_rooms": len(inhouse),
                    "total_rooms": 10,
                    "arrivals": 8,
                    "departures": 6,
                    "in_house_guests": len(inhouse),
                    "outstanding_folios_count": len(inhouse),
                    "outstanding_folios_amount": Decimal("42000.00"),
                    "weekly_room_revenue": {
                        "Mon": Decimal("48000"),
                        "Tue": Decimal("52000"),
                        "Wed": Decimal("45000"),
                        "Thu": Decimal("60000"),
                        "Fri": Decimal("72000"),
                        "Sat": Decimal("81000"),
                        "Sun": room_rev,
                    },
                }

            def get_restaurant_summary(self, start_date: str, end_date: str) -> dict[str, Any]:
                return {
                    "restaurant_revenue": restaurant_rev,
                    "food_cost": (restaurant_rev * Decimal("0.33")).quantize(Decimal("0.01")),
                    "bills_total": 42 + len(orders),
                    "bills_by_type": {"Dine-in": 28, "Takeaway": 5, "Room": 9 + sum(1 for o in orders if o["order_type"] == "Room")},
                    "weekly_restaurant_revenue": {
                        "Mon": Decimal("28000"),
                        "Tue": Decimal("31000"),
                        "Wed": Decimal("26000"),
                        "Thu": Decimal("35000"),
                        "Fri": Decimal("44000"),
                        "Sat": Decimal("52000"),
                        "Sun": restaurant_rev,
                    },
                }

            def get_accounts_summary(self, start_date: str, end_date: str) -> dict[str, Any]:
                return {
                    "money_received": Decimal("64000.00"),
                    "payables": Decimal("18500.00"),
                    "gst_summary": {"cgst": Decimal("2600.00"), "sgst": Decimal("2600.00"), "igst": Decimal("0.00")},
                }

            def get_hrms_summary(self, start_date: str, end_date: str) -> dict[str, Any]:
                return {
                    "Hotel": {"headcount": 11, "present": 10, "on_leave": 1, "absent": 0, "staff_cost": Decimal("18000.00")},
                    "Restaurant": {"headcount": 10, "present": 8, "on_leave": 1, "absent": 1, "staff_cost": Decimal("14500.00")},
                }

        kpis = get_executive_kpis(
            date(2026, 12, 17),
            date(2026, 12, 17),
            user_roles=["Owner"],
            data_source=_DemoSource(),
        )
        class _DemoAdminSource:
            def get_admin_kpis(self, business_date: str) -> dict[str, Any]:
                return {
                    "arrivals_today": 8,
                    "departures_today": 6,
                    "open_restaurant_orders": len([o for o in orders if o["status"] != "Void"]) + 5,
                    "rooms_out_of_order": 1,
                }

            def get_pending_approvals(self, business_date: str) -> list[dict[str, Any]]:
                return [a for a in state.pending_approvals if a["status"] == "Pending"]

            def get_admin_alerts(self, business_date: str) -> dict[str, Any]:
                return {
                    "low_stock": [{"item_name": "Paneer", "qty_left": "3 kg"}],
                    "absent_staff": [{"name": "3 staff absent today"}],
                    "nightly_backup_status": {"status": "Success", "last_backup_at": "02:00 AM"},
                }

            def approve_request(
                self, request_type: str, request_id: str, *, approved_by_roles: list[str]
            ) -> dict[str, Any]:
                return {"status": "Approved", "approved_by_roles": approved_by_roles}

        admin = get_admin_desk_summary(
            user_roles=["Owner"],
            business_date=date(2026, 12, 17),
            data_source=_DemoAdminSource(),
        )
        return {
            "inhouse_rooms": inhouse,
            "stays": list(self.stays.values()),
            "folios": folios,
            "orders": orders,
            "kpis": kpis,
            "admin": admin,
        }


STATE = DemoState()

DEMO_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>Hotel & Restaurant ERP — Live Interactive Demo</title>
  <style>
    :root { --green:#1B4332; --accent:#2D6A4F; --bg:#FAF8F5; --card:#FFFFFF; --text:#1C2420; --muted:#5C6B63; --amber:#E09F3E; --terra:#C85A3F; --border:#DCE3DF; }
    * { box-sizing: border-box; font-family: system-ui, -apple-system, sans-serif; }
    body { margin: 0; background: var(--bg); color: var(--text); }
    header { background: var(--green); color: #fff; padding: 16px 24px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; }
    header h1 { margin: 0; font-size: 20px; }
    header small { opacity: .85; }
    nav { display: flex; gap: 8px; flex-wrap: wrap; }
    nav button { background: rgba(255,255,255,.14); color: #fff; border: 1px solid rgba(255,255,255,.25); padding: 8px 14px; border-radius: 8px; cursor: pointer; font-weight: 600; }
    nav button.active { background: #fff; color: var(--green); }
    main { max-width: 1120px; margin: 24px auto; padding: 0 16px; }
    .panel { display: none; } .panel.active { display: block; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 16px; margin-bottom: 20px; }
    .card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 16px; }
    .kpi { font-size: 28px; font-weight: 700; color: var(--green); margin: 6px 0; }
    .btn { background: var(--green); color: #fff; border: 0; padding: 9px 14px; border-radius: 8px; cursor: pointer; font-weight: 600; }
    .btn.secondary { background: #fff; color: var(--green); border: 1px solid var(--green); }
    .btn.danger { background: var(--terra); }
    .row { display: flex; gap: 12px; flex-wrap: wrap; align-items: center; margin-bottom: 12px; }
    select, input { padding: 8px 10px; border: 1px solid var(--border); border-radius: 8px; }
    table { width: 100%; border-collapse: collapse; font-size: 14px; }
    th, td { text-align: left; padding: 8px; border-bottom: 1px solid var(--border); }
    .badge { display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 12px; font-weight: 600; background: #E9F2EC; color: var(--green); }
    .badge.void { background: #FDECE8; color: var(--terra); }
    .chart { display: flex; align-items: flex-end; gap: 14px; height: 180px; padding-top: 16px; }
    .bar-col { flex: 1; display: flex; flex-direction: column; align-items: center; height: 100%; justify-content: flex-end; gap: 4px; }
    .bar-stack { width: 100%; max-width: 48px; display: flex; flex-direction: column-reverse; }
    .bar-room { background: var(--accent); border-radius: 0 0 4px 4px; }
    .bar-rest { background: var(--amber); border-radius: 4px 4px 0 0; }
    .toast { position: fixed; bottom: 20px; right: 20px; background: var(--green); color: #fff; padding: 10px 16px; border-radius: 8px; display: none; }
  </style>
</head>
<body>
<header>
  <div>
    <h1>Hotel & Restaurant ERP — Live Demo</h1>
    <small>Max Eco Energy and Tech • Powered by live Python services (hotel_pms, restaurant_pos, executive_view)</small>
  </div>
  <nav>
    <button class="active" onclick="showTab('hotel', this)">Front Desk</button>
    <button onclick="showTab('pos', this)">Restaurant POS</button>
    <button onclick="showTab('admin', this)">Admin Desk</button>
    <button onclick="showTab('owner', this)">Owner Dashboard</button>
  </nav>
</header>
<main>
  <section id="tab-hotel" class="panel active">
    <div class="card" style="margin-bottom:16px">
      <h3>In-House Rooms & Guest Folios (Read-only Restaurant Charges)</h3>
      <div id="hotel-stays"></div>
    </div>
  </section>

  <section id="tab-pos" class="panel">
    <div class="card" style="margin-bottom:16px">
      <h3>Restaurant POS — Post Room Service to Hotel Folio</h3>
      <div class="row">
        <label>Room: <select id="pos-room"></select></label>
        <label>Item:
          <select id="pos-item">
            <option value="PANEER|Paneer Butter Masala|260">Paneer Butter Masala (₹260)</option>
            <option value="NAAN|Butter Naan|45">Butter Naan (₹45)</option>
            <option value="COFFEE|Cold Coffee|110">Cold Coffee (₹110)</option>
          </select>
        </label>
        <label>Qty: <input id="pos-qty" type="number" min="1" value="1" style="width:70px" /></label>
        <button class="btn" onclick="placeRoomOrder()">Charge to Room</button>
      </div>
      <div id="pos-orders"></div>
    </div>
  </section>

  <section id="tab-admin" class="panel">
    <div class="grid" id="admin-kpis"></div>
    <div class="grid">
      <div class="card"><h3>Waiting for Approval</h3><div id="admin-approvals"></div></div>
      <div class="card"><h3>Alerts</h3><div id="admin-alerts"></div></div>
    </div>
  </section>

  <section id="tab-owner" class="panel">
    <div class="grid" id="owner-kpis"></div>
    <div class="card">
      <h3>Revenue This Week (Rooms vs Restaurant)</h3>
      <div class="chart" id="owner-chart"></div>
    </div>
  </section>
</main>
<div class="toast" id="toast"></div>
<script>
function showTab(name, btn) {
  document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('nav button').forEach(b => b.classList.remove('active'));
  document.getElementById('tab-' + name).classList.add('active');
  btn.classList.add('active');
}
function toast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg; el.style.display = 'block';
  setTimeout(() => { el.style.display = 'none'; }, 2500);
}
async function refresh() {
  const res = await fetch('/api/state');
  const data = await res.json();

  // Hotel tab
  let hotelHtml = '<table><tr><th>Room</th><th>Guest</th><th>Source</th><th>ID (Masked)</th><th>Room-Service Charges</th></tr>';
  for (const s of data.stays) {
    const charges = data.folios[s.room] || [];
    const chargeText = charges.length
      ? charges.map(c => `<span class="badge ${c.is_voided ? 'void' : ''}">${c.description}: ₹${c.total_amount} ${c.is_voided ? '(VOIDED)' : ''}</span>`).join(' ')
      : '<span style="color:#5C6B63">No room orders yet</span>';
    hotelHtml += `<tr><td><b>${s.room}</b></td><td>${s.guest}</td><td>${s.source}</td><td>${s.id_masked}</td><td>${chargeText}</td></tr>`;
  }
  document.getElementById('hotel-stays').innerHTML = hotelHtml + '</table>';

  // POS room dropdown & orders
  document.getElementById('pos-room').innerHTML = data.inhouse_rooms.map(r => `<option value="${r.room_number}">Room ${r.room_number} — ${r.guest_display_name}</option>`).join('');
  let posHtml = '<table><tr><th>Order</th><th>Room</th><th>Total (incl. 5% GST)</th><th>Hotel Sync</th><th>Action</th></tr>';
  for (const o of data.orders) {
    posHtml += `<tr><td>${o.name}</td><td>${o.room_number || '-'}</td><td>₹${o.grand_total}</td><td><span class="badge ${o.status === 'Void' ? 'void' : ''}">${o.status === 'Void' ? 'Voided' : o.hotel_sync_status}</span></td><td>${o.status === 'Void' ? '-' : `<button class="btn danger" onclick="voidOrder('${o.name}')">Void</button>`}</td></tr>`;
  }
  document.getElementById('pos-orders').innerHTML = data.orders.length ? posHtml + '</table>' : '<p style="color:#5C6B63">Place a room-service order above to see it sync to the Hotel Folio.</p>';

  // Admin Desk
  const ak = data.admin.kpis;
  document.getElementById('admin-kpis').innerHTML = `
    <div class="card"><div>Arrivals Today</div><div class="kpi">${ak.arrivals_today}</div></div>
    <div class="card"><div>Departures Today</div><div class="kpi">${ak.departures_today}</div></div>
    <div class="card"><div>Open Orders</div><div class="kpi">${ak.open_restaurant_orders}</div></div>
    <div class="card"><div>Out of Order</div><div class="kpi">${ak.rooms_out_of_order}</div></div>`;
  document.getElementById('admin-approvals').innerHTML = data.admin.pending_approvals.length
    ? data.admin.pending_approvals.map(a => `<div class="row" style="justify-content:space-between"><span>${a.title}</span><button class="btn" onclick="approveReq('${a.request_id}','${a.request_type}')">Approve</button></div>`).join('')
    : '<p>All approvals cleared.</p>';
  const al = data.admin.alerts;
  document.getElementById('admin-alerts').innerHTML =
    al.low_stock.map(x => `<p>• Low stock: ${x.item_name} (${x.qty_left})</p>`).join('') +
    al.absent_staff.map(x => `<p>• ${x.name}</p>`).join('') +
    `<p>• Backup: ${al.nightly_backup_status.status} (${al.nightly_backup_status.last_backup_at})</p>`;

  // Owner Dashboard
  const ok = data.kpis;
  document.getElementById('owner-kpis').innerHTML = `
    <div class="card"><div>Revenue Today</div><div class="kpi">₹${ok.revenue.total_revenue}</div><small>Rooms ₹${ok.revenue.room_revenue} · Food ₹${ok.revenue.restaurant_revenue}</small></div>
    <div class="card"><div>Occupancy</div><div class="kpi">${ok.hotel.occupied_rooms} of ${ok.hotel.total_rooms}</div><small>${ok.hotel.occupancy_pct}% occupied</small></div>
    <div class="card"><div>Restaurant Bills</div><div class="kpi">${ok.restaurant.bills_total}</div><small>${ok.restaurant.bills_by_type.Room} charged to rooms</small></div>
    <div class="card"><div>Food Cost %</div><div class="kpi">${ok.restaurant.food_cost_pct}%</div><small>Target ${ok.restaurant.food_cost_target_pct}%</small></div>`;
  const maxTotal = Math.max(...ok.weekly_revenue_series.map(d => parseFloat(d.total)), 1);
  document.getElementById('owner-chart').innerHTML = ok.weekly_revenue_series.map(d => {
    const rH = Math.round((parseFloat(d.rooms) / maxTotal) * 130);
    const fH = Math.round((parseFloat(d.restaurant) / maxTotal) * 130);
    return `<div class="bar-col"><div class="bar-stack"><div class="bar-room" style="height:${rH}px" title="Rooms ₹${d.rooms}"></div><div class="bar-rest" style="height:${fH}px" title="Restaurant ₹${d.restaurant}"></div></div><small>${d.day}</small></div>`;
  }).join('');
}
async function placeRoomOrder() {
  const [code, name, rate] = document.getElementById('pos-item').value.split('|');
  const qty = parseInt(document.getElementById('pos-qty').value || '1', 10);
  const room = document.getElementById('pos-room').value;
  await fetch('/api/order', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ room, code, name, rate, qty }) });
  toast('Room order posted to Hotel Folio!');
  refresh();
}
async function voidOrder(orderId) {
  await fetch('/api/void', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ order_id: orderId }) });
  toast('Order voided & Folio charge reversed!');
  refresh();
}
async function approveReq(id, requestType) {
  await fetch('/api/approve', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify({ id, request_type: requestType }) });
  toast('Approved!');
  refresh();
}
refresh();
</script>
</body>
</html>
"""


class DemoHandler(BaseHTTPRequestHandler):
    def _send_json(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload, cls=_DecimalEncoder).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/api/state":
            self._send_json(STATE.snapshot())
            return
        body = DEMO_HTML.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:  # noqa: N802
        length = int(self.headers.get("Content-Length", "0"))
        raw = json.loads(self.rfile.read(length) or b"{}")
        if self.path == "/api/order":
            order = STATE.pos.create_order(
                outlet="Main Dining",
                order_type="Room",
                room_number=raw["room"],
                items=[{"item_code": raw["code"], "item_name": raw["name"], "qty": int(raw["qty"]), "rate": raw["rate"]}],
                sync_immediately=True,
            )
            self._send_json({"ok": True, "order": order.name})
            return
        if self.path == "/api/void":
            STATE.pos.void_order(raw["order_id"], sync_immediately=True)
            self._send_json({"ok": True})
            return
        if self.path == "/api/approve":
            approve_pending_request(raw["request_type"], raw["id"], user_roles=["Owner"])
            for item in STATE.pending_approvals:
                if item["request_id"] == raw["id"]:
                    item["status"] = "Approved"
            self._send_json({"ok": True})
            return
        self._send_json({"error": "Not found"}, status=404)

    def log_message(self, format: str, *args: Any) -> None:
        return


def main() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 8765), DemoHandler)
    print("Hospitality ERP Live Demo running at http://127.0.0.1:8765")
    server.serve_forever()


if __name__ == "__main__":
    main()
