/* global frappe, __ */

frappe.pages["restaurant_pos_terminal"].on_page_load = function (wrapper) {
  const page = frappe.ui.make_app_page({
    parent: wrapper,
    title: __("Restaurant POS Terminal"),
    single_column: true,
  });

  $(frappe.render_template("restaurant_pos_terminal", {})).appendTo(page.main);

  // Fixed-point integer cents/paise helpers to avoid IEEE-754 float drift in cart display
  const DecimalMoney = {
    toCents(value) {
      const str = String(value == null ? "0" : value).trim();
      if (!str || Number.isNaN(Number(str))) return 0;
      const neg = str.startsWith("-") ? -1 : 1;
      const clean = neg < 0 ? str.slice(1) : str;
      const parts = clean.split(".");
      const whole = parseInt(parts[0] || "0", 10);
      const frac = ((parts[1] || "") + "00").slice(0, 2);
      return neg * (whole * 100 + parseInt(frac, 10));
    },
    roundHalfUp(numerator, denominator) {
      return Math.round(numerator / denominator);
    },
    formatCents(cents) {
      const neg = cents < 0 ? "-" : "";
      const abs = Math.abs(cents);
      const whole = Math.floor(abs / 100);
      const frac = String(abs % 100).padStart(2, "0");
      return `${neg}${whole}.${frac}`;
    },
    toNumber(cents) {
      return Number(this.formatCents(cents));
    },
  };

  const TABLE_STATUS_CONFIG = {
    Free: { label: "Free", className: "is-free" },
    Available: { label: "Free", className: "is-free" },
    Cooking: { label: "Cooking", className: "is-cooking" },
    Preparing: { label: "Cooking", className: "is-cooking" },
    Open: { label: "Open", className: "is-open" },
    Occupied: { label: "Open", className: "is-open" },
    Placed: { label: "Open", className: "is-open" },
    Reserved: { label: "Open", className: "is-open" },
    Ready: { label: "Ready", className: "is-ready" },
    "Bill due": { label: "Bill due", className: "is-bill-due" },
    "Bill Due": { label: "Bill due", className: "is-bill-due" },
    Served: { label: "Bill due", className: "is-bill-due" },
  };

  function getTableStatusMeta(rawStatus) {
    return TABLE_STATUS_CONFIG[rawStatus] || TABLE_STATUS_CONFIG.Free;
  }

  function escapeHtml(text) {
    if (frappe.utils && typeof frappe.utils.escape_html === "function") {
      return frappe.utils.escape_html(String(text == null ? "" : text));
    }
    return String(text == null ? "" : text)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  const state = {
    outlet: null,
    taxRateStr: "5.0",
    orderType: "Dine-in",
    selectedTable: "",
    selectedRoom: "",
    selectedGuestName: "",
    tableStatusFilter: "All",
    activeCategory: "All",
    searchQuery: "",
    activeOrderName: null,
    outlets: [],
    tables: [],
    inhouseRooms: [],
    menuItems: [],
    cart: [], // [{ item_code, item_name, rate_cents, qty, kitchen_station }]
  };

  const $root = $(page.main).find(".pos-terminal-page");
  const $outletSelect = $root.find("#pos-outlet-select");
  const $tableWrap = $root.find("#pos-table-selector-wrap");
  const $tableSelect = $root.find("#pos-table-select");
  const $selectedTableStatus = $root.find("#pos-selected-table-status");
  const $tableStatusBar = $root.find("#pos-table-status-bar");
  const $tablePills = $root.find("#pos-table-pills");
  const $roomWrap = $root.find("#pos-room-selector-wrap");
  const $roomSelect = $root.find("#pos-room-select");
  const $categoryBar = $root.find("#pos-category-bar");
  const $menuGrid = $root.find("#pos-menu-grid");
  const $cartItems = $root.find("#pos-cart-items");
  const $cartContext = $root.find("#pos-cart-context");
  const $orderBadge = $root.find("#pos-active-order-badge");
  const $netTotal = $root.find("#pos-net-total");
  const $taxTotal = $root.find("#pos-tax-total");
  const $taxRateLabel = $root.find("#pos-tax-rate-label");
  const $grandTotal = $root.find("#pos-grand-total");
  const $notesInput = $root.find("#pos-order-notes");

  function computeCartTotals() {
    let netCents = 0;
    for (const row of state.cart) {
      netCents += row.rate_cents * row.qty;
    }
    const taxRateBps = DecimalMoney.toCents(state.taxRateStr); // 5.0% -> 500 bps (500 / 10000)
    const taxCents = DecimalMoney.roundHalfUp(netCents * taxRateBps, 10000);
    const grandCents = netCents + taxCents;
    return { netCents, taxCents, grandCents };
  }

  function renderOrderTypeUI() {
    $root.find(".pos-tab-btn").each(function () {
      const type = $(this).data("order-type");
      const active = type === state.orderType;
      $(this).toggleClass("is-active", active).attr("aria-selected", active ? "true" : "false");
    });

    $tableWrap.toggleClass("is-hidden", state.orderType !== "Dine-in");
    $tableStatusBar.toggleClass("is-hidden", state.orderType !== "Dine-in");
    $roomWrap.toggleClass("is-hidden", state.orderType !== "Room");

    if (state.orderType === "Room") {
      loadInhouseRooms();
    }
    renderCartContext();
  }

  function renderSelectedTableStatus() {
    const tableObj = state.tables.find((t) => t.name === state.selectedTable);
    if (!tableObj) {
      $selectedTableStatus.addClass("is-hidden");
      return;
    }
    const meta = getTableStatusMeta(tableObj.status);
    $selectedTableStatus
      .removeClass("is-hidden is-free is-cooking is-open is-ready is-bill-due")
      .addClass(meta.className)
      .text(meta.label);
  }

  function renderTablePills() {
    $root.find(".pos-status-filter").each(function () {
      const filterVal = $(this).data("status-filter");
      $(this).toggleClass("is-active", filterVal === state.tableStatusFilter);
    });

    $tablePills.empty();
    const visibleTables = state.tables.filter((t) => {
      if (state.tableStatusFilter === "All") return true;
      return getTableStatusMeta(t.status).label === state.tableStatusFilter;
    });

    for (const t of visibleTables) {
      const meta = getTableStatusMeta(t.status);
      const $pill = $("<button>")
        .attr("type", "button")
        .addClass(`pos-status-pill pos-table-pill ${meta.className}`)
        .toggleClass("is-selected", t.name === state.selectedTable)
        .text(`T${t.table_number} • ${meta.label}`)
        .on("click", () => {
          state.selectedTable = t.name;
          $tableSelect.val(t.name);
          renderSelectedTableStatus();
          renderTablePills();
          renderCartContext();
        });
      $tablePills.append($pill);
    }
  }

  function renderCartContext() {
    if (state.orderType === "Dine-in") {
      $cartContext.text(state.selectedTable ? `Dine-in • Table ${state.selectedTable}` : "Dine-in • Select Table");
    } else if (state.orderType === "Takeaway") {
      $cartContext.text("Takeaway Order");
    } else {
      const roomLabel = state.selectedRoom
        ? `Room ${state.selectedRoom}${state.selectedGuestName ? ` (${state.selectedGuestName})` : ""}`
        : "Select In-House Room";
      $cartContext.text(`Room Service • ${roomLabel}`);
    }
  }

  function renderCategories() {
    const categories = ["All", ...new Set(state.menuItems.map((m) => m.item_group || "Menu"))];
    $categoryBar.empty();
    for (const cat of categories) {
      const $btn = $("<button>")
        .attr("type", "button")
        .addClass("pos-category-pill")
        .toggleClass("is-active", cat === state.activeCategory)
        .text(cat)
        .on("click", () => {
          state.activeCategory = cat;
          renderCategories();
          renderMenuGrid();
        });
      $categoryBar.append($btn);
    }
  }

  function renderMenuGrid() {
    const q = state.searchQuery.trim().toLowerCase();
    const filtered = state.menuItems.filter((item) => {
      const catMatch = state.activeCategory === "All" || (item.item_group || "Menu") === state.activeCategory;
      const qMatch =
        !q ||
        (item.item_name || "").toLowerCase().includes(q) ||
        (item.item_code || "").toLowerCase().includes(q);
      return catMatch && qMatch;
    });

    $menuGrid.empty();
    if (!filtered.length) {
      $menuGrid.append($("<div>").addClass("pos-cart-empty").text(__("No menu items match your filter.")));
      return;
    }

    for (const item of filtered) {
      const rateCents = DecimalMoney.toCents(item.standard_rate || 0);
      const $card = $("<button>")
        .attr("type", "button")
        .addClass("pos-menu-card")
        .on("click", () => addToCart(item));

      $card.append($("<div>").addClass("pos-menu-item-name").text(item.item_name || item.item_code));
      const $meta = $("<div>").addClass("pos-menu-item-meta");
      $meta.append($("<span>").text(item.item_group || "Menu"));
      $meta.append($("<span>").addClass("pos-menu-item-price").text(DecimalMoney.formatCents(rateCents)));
      $card.append($meta);
      $menuGrid.append($card);
    }
  }

  function addToCart(item) {
    const rateCents = DecimalMoney.toCents(item.standard_rate || 0);
    const existing = state.cart.find((row) => row.item_code === item.item_code);
    if (existing) {
      existing.qty += 1;
    } else {
      state.cart.push({
        item_code: item.item_code,
        item_name: item.item_name || item.item_code,
        rate_cents: rateCents,
        qty: 1,
        kitchen_station: item.kitchen_station || "",
      });
    }
    renderCart();
  }

  function updateCartQty(itemCode, delta) {
    const idx = state.cart.findIndex((row) => row.item_code === itemCode);
    if (idx === -1) return;
    state.cart[idx].qty += delta;
    if (state.cart[idx].qty <= 0) {
      state.cart.splice(idx, 1);
    }
    renderCart();
  }

  function renderCart() {
    $cartItems.empty();
    if (!state.cart.length) {
      $cartItems.append($("<div>").addClass("pos-cart-empty").text(__("Tap menu items to add to order.")));
    } else {
      for (const row of state.cart) {
        const lineCents = row.rate_cents * row.qty;
        const $row = $("<div>").addClass("pos-cart-row");
        const $info = $("<div>");
        $info.append($("<div>").addClass("pos-cart-row-name").text(row.item_name));
        $info.append(
          $("<div>")
            .addClass("pos-cart-row-rate")
            .text(`${DecimalMoney.formatCents(row.rate_cents)} each`)
        );

        const $stepper = $("<div>").addClass("pos-qty-stepper");
        $stepper.append(
          $("<button>")
            .attr("type", "button")
            .addClass("pos-qty-btn")
            .attr("aria-label", `Decrease ${row.item_name}`)
            .text("-")
            .on("click", () => updateCartQty(row.item_code, -1))
        );
        $stepper.append($("<span>").addClass("pos-qty-val").text(String(row.qty)));
        $stepper.append(
          $("<button>")
            .attr("type", "button")
            .addClass("pos-qty-btn")
            .attr("aria-label", `Increase ${row.item_name}`)
            .text("+")
            .on("click", () => updateCartQty(row.item_code, 1))
        );

        const $amount = $("<div>")
          .addClass("pos-cart-row-amount")
          .text(DecimalMoney.formatCents(lineCents));

        $row.append($info, $stepper, $amount);
        $cartItems.append($row);
      }
    }

    const { netCents, taxCents, grandCents } = computeCartTotals();
    $taxRateLabel.text(state.taxRateStr);
    $netTotal.text(DecimalMoney.formatCents(netCents));
    $taxTotal.text(DecimalMoney.formatCents(taxCents));
    $grandTotal.text(DecimalMoney.formatCents(grandCents));

    if (state.activeOrderName) {
      $orderBadge.text(state.activeOrderName).removeClass("is-hidden");
    } else {
      $orderBadge.addClass("is-hidden");
    }
  }

  function loadOutlets() {
    frappe.call({
      method: "frappe.client.get_list",
      args: {
        doctype: "Restaurant Outlet",
        fields: ["name", "outlet_name", "tax_rate", "is_active"],
        filters: { is_active: 1 },
        limit_page_length: 50,
      },
      callback(r) {
        state.outlets = r.message || [];
        $outletSelect.empty();
        for (const o of state.outlets) {
          $outletSelect.append($("<option>").val(o.name).text(o.outlet_name || o.name));
        }
        if (state.outlets.length) {
          state.outlet = state.outlets[0].name;
          state.taxRateStr = String(state.outlets[0].tax_rate || "5.0");
          loadTables();
        }
        renderCart();
      },
    });
  }

  function loadTables() {
    if (!state.outlet) return;
    frappe.call({
      method: "frappe.client.get_list",
      args: {
        doctype: "Restaurant Table",
        fields: ["name", "table_number", "area", "status", "current_order"],
        filters: { outlet: state.outlet },
        order_by: "table_number asc",
        limit_page_length: 100,
      },
      callback(r) {
        state.tables = r.message || [];
        $tableSelect.empty();
        $tableSelect.append($("<option>").val("").text(__("-- Select Table --")));
        for (const t of state.tables) {
          const meta = getTableStatusMeta(t.status);
          const label = `${t.table_number}${t.area ? ` (${t.area})` : ""} - ${meta.label}`;
          $tableSelect.append($("<option>").val(t.name).text(label));
        }
        if (state.selectedTable) {
          $tableSelect.val(state.selectedTable);
        }
        renderSelectedTableStatus();
        renderTablePills();
      },
    });
  }

  function loadInhouseRooms() {
    frappe.call({
      method: "hotel_pms.public_api.get_inhouse_rooms",
      callback(r) {
        state.inhouseRooms = r.message || [];
        $roomSelect.empty();
        $roomSelect.append($("<option>").val("").text(__("-- Select In-House Room --")));
        for (const room of state.inhouseRooms) {
          const label = `${room.room_number} - ${room.guest_display_name}`;
          $roomSelect
            .append(
              $("<option>")
                .val(room.room_number)
                .attr("data-guest-name", room.guest_display_name || "")
                .text(label)
            );
        }
      },
    });
  }

  function loadMenuItems() {
    frappe.call({
      method: "frappe.client.get_list",
      args: {
        doctype: "Item",
        fields: ["name as item_code", "item_name", "item_group", "standard_rate"],
        filters: { is_sales_item: 1, disabled: 0 },
        limit_page_length: 200,
      },
      callback(r) {
        state.menuItems = r.message || [];
        renderCategories();
        renderMenuGrid();
      },
    });
  }

  function sendKOT() {
    if (!state.outlet) {
      frappe.msgprint(__("Please select an active Restaurant Outlet."));
      return;
    }
    if (!state.cart.length) {
      frappe.msgprint(__("Add at least one item before sending a KOT."));
      return;
    }
    if (state.orderType === "Dine-in" && !state.selectedTable) {
      frappe.msgprint(__("Please select a table for Dine-in orders."));
      return;
    }
    if (state.orderType === "Room" && !state.selectedRoom) {
      frappe.msgprint(__("Please select an in-house room for Room Service orders."));
      return;
    }

    const { netCents, taxCents, grandCents } = computeCartTotals();
    const orderDoc = {
      doctype: "Table Order",
      outlet: state.outlet,
      order_type: state.orderType,
      table: state.orderType === "Dine-in" ? state.selectedTable : null,
      room_number: state.orderType === "Room" ? state.selectedRoom : null,
      guest_name: state.orderType === "Room" ? state.selectedGuestName : "",
      status: "Placed",
      payment_mode: state.orderType === "Room" ? "Room Charge" : "",
      net_total: DecimalMoney.toNumber(netCents),
      tax_total: DecimalMoney.toNumber(taxCents),
      grand_total: DecimalMoney.toNumber(grandCents),
      notes: $notesInput.val() || "",
      items: state.cart.map((row) => ({
        item_code: row.item_code,
        item_name: row.item_name,
        qty: row.qty,
        rate: DecimalMoney.toNumber(row.rate_cents),
        amount: DecimalMoney.toNumber(row.rate_cents * row.qty),
        kitchen_station: row.kitchen_station || undefined,
        kitchen_status: "New",
      })),
    };

    frappe.call({
      method: "frappe.client.insert",
      args: { doc: orderDoc },
      freeze: true,
      freeze_message: __("Sending KOT..."),
      callback(r) {
        if (r.message) {
          state.activeOrderName = r.message.name;
          frappe.show_alert({ message: __("Order {0} sent to kitchen", [r.message.name]), indicator: "green" });
          state.cart = [];
          $notesInput.val("");
          renderCart();
          loadTables();
        }
      },
    });
  }

  function chargeToRoom() {
    if (state.orderType !== "Room") {
      state.orderType = "Room";
      renderOrderTypeUI();
      frappe.show_alert({ message: __("Select an in-house room to charge this order."), indicator: "blue" });
      return;
    }
    sendKOT();
  }

  function buildBillHtml() {
    const { netCents, taxCents, grandCents } = computeCartTotals();
    const outletObj = state.outlets.find((o) => o.name === state.outlet);
    const outletName = (outletObj && outletObj.outlet_name) || state.outlet || "Restaurant POS";
    const contextText = $cartContext.text() || state.orderType;
    const orderRef = state.activeOrderName ? `<div>Order: ${escapeHtml(state.activeOrderName)}</div>` : "";
    const notesVal = ($notesInput.val() || "").trim();
    const notesHtml = notesVal ? `<div class="pos-receipt-notes">Notes: ${escapeHtml(notesVal)}</div>` : "";

    const rowsHtml = state.cart
      .map((row) => {
        const lineCents = row.rate_cents * row.qty;
        return `<tr>
          <td>${escapeHtml(row.item_name)}</td>
          <td>${row.qty}</td>
          <td>${escapeHtml(DecimalMoney.formatCents(lineCents))}</td>
        </tr>`;
      })
      .join("");

    return `<div class="pos-receipt-preview">
      <div class="pos-receipt-header">
        <strong>${escapeHtml(outletName)}</strong>
        <div>${escapeHtml(contextText)}</div>
        ${orderRef}
        <div>${escapeHtml(new Date().toLocaleString())}</div>
      </div>
      <table class="pos-receipt-table">
        <thead>
          <tr><th>Item</th><th>Qty</th><th>Amount</th></tr>
        </thead>
        <tbody>${rowsHtml || '<tr><td colspan="3">Active order bill</td></tr>'}</tbody>
      </table>
      <div class="pos-receipt-totals">
        <div class="pos-receipt-total-row"><span>Subtotal</span><span>${escapeHtml(DecimalMoney.formatCents(netCents))}</span></div>
        <div class="pos-receipt-total-row"><span>Tax (${escapeHtml(state.taxRateStr)}%)</span><span>${escapeHtml(DecimalMoney.formatCents(taxCents))}</span></div>
        <div class="pos-receipt-total-row pos-receipt-grand"><span>Grand Total</span><span>${escapeHtml(DecimalMoney.formatCents(grandCents))}</span></div>
      </div>
      ${notesHtml}
    </div>`;
  }

  function openPrintWindow(receiptHtml) {
    const win = window.open("", "_blank", "width=420,height=640");
    if (!win) {
      frappe.msgprint(__("Please allow pop-ups to print the bill."));
      return;
    }
    win.document.write(
      `<!doctype html><html><head><title>Bill Preview</title><style>
        body { font-family: "Courier New", Courier, monospace; padding: 16px; color: #111; }
        .pos-receipt-header { text-align: center; border-bottom: 1px dashed #666; padding-bottom: 8px; margin-bottom: 10px; }
        .pos-receipt-table { width: 100%; border-collapse: collapse; margin-bottom: 10px; }
        .pos-receipt-table th, .pos-receipt-table td { padding: 4px 2px; text-align: left; }
        .pos-receipt-table th:last-child, .pos-receipt-table td:last-child { text-align: right; }
        .pos-receipt-totals { border-top: 1px dashed #666; padding-top: 8px; }
        .pos-receipt-total-row { display: flex; justify-content: space-between; }
        .pos-receipt-grand { font-weight: 700; margin-top: 4px; }
      </style></head><body>${receiptHtml}</body></html>`
    );
    win.document.close();
    win.focus();
    win.print();
  }

  function printBill() {
    if (!state.cart.length && !state.activeOrderName) {
      frappe.msgprint(__("Add items or select an active order before printing a bill."));
      return;
    }
    const receiptHtml = buildBillHtml();
    if (frappe.ui && typeof frappe.ui.Dialog === "function") {
      const dialog = new frappe.ui.Dialog({
        title: __("Print Bill Preview"),
        fields: [{ fieldtype: "HTML", fieldname: "receipt_html", options: receiptHtml }],
        primary_action_label: __("Print"),
        primary_action() {
          openPrintWindow(receiptHtml);
          dialog.hide();
        },
      });
      dialog.show();
      return;
    }
    openPrintWindow(receiptHtml);
  }

  function voidOrder() {
    if (!state.activeOrderName) {
      state.cart = [];
      $notesInput.val("");
      renderCart();
      frappe.show_alert({ message: __("Cart cleared"), indicator: "orange" });
      return;
    }

    frappe.confirm(
      __("Void order {0}? This will cancel its KOTs and reverse any room charge.", [state.activeOrderName]),
      () => {
        frappe.call({
          method: "frappe.client.set_value",
          args: {
            doctype: "Table Order",
            name: state.activeOrderName,
            fieldname: "status",
            value: "Void",
          },
          callback() {
            frappe.show_alert({ message: __("Order {0} voided", [state.activeOrderName]), indicator: "red" });
            state.activeOrderName = null;
            state.cart = [];
            $notesInput.val("");
            renderCart();
            loadTables();
          },
        });
      }
    );
  }

  // Event bindings
  $root.find(".pos-tab-btn").on("click", function () {
    state.orderType = $(this).data("order-type");
    renderOrderTypeUI();
  });

  $outletSelect.on("change", function () {
    state.outlet = $(this).val();
    const outletObj = state.outlets.find((o) => o.name === state.outlet);
    state.taxRateStr = String((outletObj && outletObj.tax_rate) || "5.0");
    loadTables();
    renderCart();
  });

  $tableSelect.on("change", function () {
    state.selectedTable = $(this).val();
    renderSelectedTableStatus();
    renderTablePills();
    renderCartContext();
  });

  $root.find(".pos-status-filter").on("click", function () {
    state.tableStatusFilter = $(this).data("status-filter") || "All";
    renderTablePills();
  });

  $roomSelect.on("change", function () {
    state.selectedRoom = $(this).val();
    state.selectedGuestName = $(this).find("option:selected").attr("data-guest-name") || "";
    renderCartContext();
  });

  $root.find("#pos-refresh-rooms-btn").on("click", loadInhouseRooms);
  $root.find("#pos-item-search").on("input", function () {
    state.searchQuery = $(this).val() || "";
    renderMenuGrid();
  });
  $root.find("#pos-send-kot-btn").on("click", sendKOT);
  $root.find("#pos-charge-room-btn").on("click", chargeToRoom);
  $root.find("#pos-print-bill-btn").on("click", printBill);
  $root.find("#pos-void-btn").on("click", voidOrder);

  // Initial load
  renderOrderTypeUI();
  renderCart();
  loadOutlets();
  loadMenuItems();
};
