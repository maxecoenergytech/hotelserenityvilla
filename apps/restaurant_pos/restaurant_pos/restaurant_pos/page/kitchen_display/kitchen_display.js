/* global frappe, __ */

frappe.pages["kitchen_display"].on_page_load = function (wrapper) {
  const page = frappe.ui.make_app_page({
    parent: wrapper,
    title: __("Kitchen Display"),
    single_column: true,
  });

  $(frappe.render_template("kitchen_display", {})).appendTo(page.main);

  const STATUSES = ["New", "Preparing", "Ready", "Served"];
  const NEXT_STATUS = {
    New: "Preparing",
    Preparing: "Ready",
    Ready: "Served",
  };
  const ACTION_LABEL = {
    New: __("Start Preparing"),
    Preparing: __("Mark Ready"),
    Ready: __("Mark Served"),
  };

  const state = {
    stationFilter: "All",
    kots: [],
    stations: [],
    refreshTimer: null,
  };

  const $root = $(page.main).find(".kds-page");
  const $stationFilter = $root.find("#kds-station-filter");

  function parseItems(itemsJson) {
    if (!itemsJson) return [];
    if (Array.isArray(itemsJson)) return itemsJson;
    try {
      const parsed = JSON.parse(itemsJson);
      return Array.isArray(parsed) ? parsed : [];
    } catch (_err) {
      return [];
    }
  }

  function advanceKotStatus(kotName, nextStatus) {
    frappe.call({
      method: "frappe.client.set_value",
      args: {
        doctype: "KOT",
        name: kotName,
        fieldname: "status",
        value: nextStatus,
      },
      callback() {
        frappe.show_alert({
          message: __("KOT {0} moved to {1}", [kotName, nextStatus]),
          indicator: "green",
        });
        loadKots();
      },
    });
  }

  function renderBoard() {
    const filtered = state.kots.filter((kot) => {
      return state.stationFilter === "All" || kot.kitchen_station === state.stationFilter;
    });

    for (const status of STATUSES) {
      const group = filtered.filter((k) => k.status === status);
      $root.find(`[data-count-for="${status}"]`).text(String(group.length));

      const $list = $root.find(`[data-list-for="${status}"]`);
      $list.empty();

      if (!group.length) {
        $list.append($("<div>").addClass("kds-empty").text(__("No {0} tickets", [status])));
        continue;
      }

      for (const kot of group) {
        const $card = $("<div>").addClass("kds-card").attr("data-kot", kot.name);

        const $top = $("<div>").addClass("kds-card-top");
        const contextLabel = kot.table_number
          ? `${kot.order_type || "Dine-in"} • Table ${kot.table_number}`
          : kot.order_type || "Takeaway";
        const $titleBlock = $("<div>");
        $titleBlock.append($("<div>").addClass("kds-kot-id").text(kot.name));
        $titleBlock.append($("<div>").addClass("kds-kot-meta").text(contextLabel));

        $top.append($titleBlock);
        if (kot.kitchen_station) {
          $top.append($("<span>").addClass("kds-station-tag").text(kot.kitchen_station));
        }
        $card.append($top);

        const items = parseItems(kot.items_json);
        const $ul = $("<ul>").addClass("kds-items");
        for (const item of items) {
          const $li = $("<li>").addClass("kds-item-row");
          const $left = $("<div>");
          $left.append($("<span>").addClass("kds-item-qty").text(`${item.qty || 1}x`));
          $left.append($("<span>").text(item.item_name || item.item_code || "Item"));
          if (item.modifiers || item.notes) {
            $left.append(
              $("<div>")
                .addClass("kds-item-notes")
                .text([item.modifiers, item.notes].filter(Boolean).join(" • "))
            );
          }
          $li.append($left);
          $ul.append($li);
        }
        $card.append($ul);

        const nextStatus = NEXT_STATUS[status];
        if (nextStatus) {
          const $btn = $("<button>")
            .attr("type", "button")
            .addClass("kds-advance-btn")
            .text(ACTION_LABEL[status])
            .on("click", () => advanceKotStatus(kot.name, nextStatus));
          $card.append($btn);
        }

        $list.append($card);
      }
    }
  }

  function loadStations() {
    frappe.call({
      method: "frappe.client.get_list",
      args: {
        doctype: "Kitchen Station",
        fields: ["name"],
        limit_page_length: 50,
      },
      callback(r) {
        state.stations = (r.message || []).map((s) => s.name);
        $stationFilter.empty().append($("<option>").val("All").text(__("All Stations")));
        for (const st of state.stations) {
          $stationFilter.append($("<option>").val(st).text(st));
        }
      },
    });
  }

  function loadKots() {
    frappe.call({
      method: "frappe.client.get_list",
      args: {
        doctype: "KOT",
        fields: [
          "name",
          "table_order",
          "outlet",
          "kitchen_station",
          "table_number",
          "order_type",
          "status",
          "items_json",
          "created_at",
        ],
        filters: [["status", "in", STATUSES]],
        order_by: "creation asc",
        limit_page_length: 200,
      },
      callback(r) {
        state.kots = r.message || [];
        renderBoard();
      },
    });
  }

  $stationFilter.on("change", function () {
    state.stationFilter = $(this).val();
    renderBoard();
  });

  $root.find("#kds-refresh-btn").on("click", loadKots);

  // Realtime updates for incoming or updated KOTs
  if (frappe.realtime && typeof frappe.realtime.on === "function") {
    frappe.realtime.on("kot_update", () => loadKots());
    frappe.realtime.on("kitchen_display_refresh", () => loadKots());
  }

  // Fallback polling auto-refresh every 15 seconds
  state.refreshTimer = window.setInterval(loadKots, 15000);
  $(wrapper).on("remove", () => {
    if (state.refreshTimer) {
      window.clearInterval(state.refreshTimer);
      state.refreshTimer = null;
    }
  });

  loadStations();
  loadKots();
};
