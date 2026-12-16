frappe.pages["executive-dashboard"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Executive Dashboard"),
		single_column: true,
	});

	$(frappe.render_template("executive_dashboard", {})).appendTo(page.body);

	const DRILLDOWN_ROUTES = {
		room_revenue: { module: "hotel_pms", report: "Hotel Revenue Summary" },
		occupancy: { module: "hotel_pms", report: "Occupancy & Room Status" },
		arrivals: { module: "hotel_pms", report: "Arrivals & Departures" },
		outstanding_folios: { module: "hotel_pms", report: "Outstanding Folios" },
		restaurant_revenue: { module: "restaurant_pos", report: "Restaurant Daily Sales" },
		top_selling_items: { module: "restaurant_pos", report: "Item-wise Restaurant Sales" },
		gst_summary: { module: "accounts", report: "GST Summary" },
		money_received: { module: "accounts", report: "Payment Entry Summary" },
		payables: { module: "accounts", report: "Accounts Payable" },
		staff_attendance: { module: "hrms_attendance", report: "Monthly Attendance Sheet" },
		staff_cost: { module: "hrms_payroll", report: "Salary Register" },
	};

	const MODULE_ROLE_MAP = {
		hotel_pms: ["Owner", "Hotel Manager", "Front Desk", "Housekeeping", "Accountant"],
		restaurant_pos: ["Owner", "Restaurant Manager", "Waiter", "Kitchen", "Accountant"],
		accounts: ["Owner", "Accountant"],
		hrms_attendance: ["Owner", "HR Manager", "Department Head"],
		hrms_payroll: ["Owner", "HR Manager"],
	};

	const $root = $(page.body).find(".exec-dashboard");
	const $startInput = $root.find("#exec-start-date");
	const $endInput = $root.find("#exec-end-date");
	const today = frappe.datetime.get_today();
	const monthStart = frappe.datetime.month_start();

	$startInput.val(today);
	$endInput.val(today);

	function hasDrilldownPermission(metricKey) {
		const target = DRILLDOWN_ROUTES[metricKey];
		if (!target) {
			return false;
		}
		const allowedRoles = MODULE_ROLE_MAP[target.module] || [];
		const userRoles = frappe.user_roles || [];
		return allowedRoles.some((role) => userRoles.includes(role));
	}

	function applyDrilldownPermissions() {
		$root.find(".exec-drilldown-btn").each(function () {
			const $btn = $(this);
			const metricKey = $btn.data("metric");
			if (hasDrilldownPermission(metricKey)) {
				$btn.removeClass("is-disabled").prop("disabled", false);
			} else {
				$btn.addClass("is-disabled").prop("disabled", true);
			}
		});
	}

	function formatMoney(value) {
		if (value === null || value === undefined) {
			return __("Restricted");
		}
		return format_currency(value);
	}

	function renderTopItems(items) {
		const $tbody = $root.find("#exec-top-items-body");
		$tbody.empty();

		if (!items || !items.length) {
			$tbody.append(
				`<tr><td colspan="3" class="exec-empty-cell">${__("No restaurant sales recorded for this period.")}</td></tr>`
			);
			return;
		}

		items.slice(0, 10).forEach((item) => {
			const name = frappe.utils.escape_html(item.item_name || item.item_code || "");
			const qty = cint(item.qty || 0);
			const rev = formatMoney(item.revenue || 0);
			$tbody.append(
				`<tr><td>${name}</td><td class="text-right">${qty}</td><td class="text-right">${rev}</td></tr>`
			);
		});
	}

	function renderWeeklyRevenueChart(series) {
		const $chart = $root.find("#exec-weekly-revenue-chart");
		$chart.empty();

		const rows = Array.isArray(series) ? series : [];
		if (!rows.length) {
			$chart.append(`<p class="exec-empty-cell">${__("No weekly revenue data available.")}</p>`);
			return;
		}

		const totals = rows.map((row) => flt(row.rooms || 0) + flt(row.restaurant || 0));
		const maxTotal = Math.max(...totals, 0);

		rows.forEach((row) => {
			const rooms = flt(row.rooms || 0);
			const restaurant = flt(row.restaurant || 0);
			const total = rooms + restaurant;
			const roomsPct = maxTotal > 0 ? Math.round((rooms / maxTotal) * 100) : 0;
			const restPct = maxTotal > 0 ? Math.round((restaurant / maxTotal) * 100) : 0;
			const day = frappe.utils.escape_html(row.day || "");
			const title = `${day}: ${__("Rooms")} ${formatMoney(rooms)} | ${__("Restaurant")} ${formatMoney(restaurant)}`;

			$chart.append(`
				<div class="exec-chart-col" title="${frappe.utils.escape_html(title)}">
					<div class="exec-chart-total">${formatMoney(total)}</div>
					<div class="exec-chart-bar-wrap">
						<div class="exec-bar-segment exec-bar-restaurant" style="height: ${restPct}%;"></div>
						<div class="exec-bar-segment exec-bar-rooms" style="height: ${roomsPct}%;"></div>
					</div>
					<div class="exec-chart-day">${day}</div>
				</div>
			`);
		});
	}

	function renderFoodCost(rest) {
		const pct = flt((rest && rest.food_cost_pct) || 0, 1);
		const target = flt((rest && rest.food_cost_target_pct) || 30, 1);
		const isAlert = Boolean(rest && rest.food_cost_alert);

		$root.find("#kpi-food-cost-pct").text(`${pct}%`);
		$root.find("#kpi-food-cost-target").text(`${target}%`);

		const $row = $root.find("#exec-food-cost-row");
		const $badge = $root.find("#kpi-food-cost-alert");
		if (isAlert) {
			$row.addClass("is-alert");
			$badge.removeClass("hidden");
		} else {
			$row.removeClass("is-alert");
			$badge.addClass("hidden");
		}
	}

	function renderStaffProfitCentres(staffMap) {
		["Hotel", "Restaurant"].forEach((centre) => {
			const key = centre.toLowerCase();
			const entry = (staffMap && staffMap[centre]) || {};
			const headcount = cint(entry.headcount || 0);
			const present = cint(entry.present || 0);
			const onLeave = cint(entry.on_leave || 0);
			const absent = cint(entry.absent || 0);

			$root.find(`#staff-${key}-stats`).text(
				__("Present: {0}/{1} | Leave: {2} | Absent: {3}", [present, headcount, onLeave, absent])
			);

			if (entry.salary_redacted || entry.staff_cost === null || entry.staff_cost === undefined) {
				$root.find(`#staff-${key}-cost`).text(__("Cost: Restricted"));
			} else {
				$root.find(`#staff-${key}-cost`).text(__("Cost: {0}", [formatMoney(entry.staff_cost)]));
			}
		});
	}

	function renderAlerts(kpis) {
		const alerts = [];
		const explicitAlerts = kpis.alerts || [];
		explicitAlerts.forEach((msg) => alerts.push(String(msg)));

		const hotel = kpis.hotel || {};
		const folios = hotel.outstanding_folios || {};
		if (cint(folios.count) > 0) {
			alerts.push(
				__("{0} outstanding folios totalling {1}.", [
					cint(folios.count),
					formatMoney(folios.amount || 0),
				])
			);
		}

		const staff = kpis.staff_by_profit_centre || {};
		["Hotel", "Restaurant"].forEach((centre) => {
			const absent = cint((staff[centre] && staff[centre].absent) || 0);
			if (absent > 0) {
				alerts.push(__("{0} staff absent in {1}.", [absent, centre]));
			}
		});

		const $list = $root.find("#exec-alerts-list");
		$list.empty();
		$root.find("#exec-alerts-count").text(__("{0} alerts", [alerts.length]));

		if (!alerts.length) {
			$list.append(
				`<li class="exec-alert-item exec-alert-ok">${__("No active alerts for the selected period.")}</li>`
			);
			return;
		}

		alerts.forEach((msg) => {
			$list.append(`<li class="exec-alert-item">${frappe.utils.escape_html(msg)}</li>`);
		});
	}

	function renderKpis(kpis, mtdKpis) {
		const rev = kpis.revenue || {};
		$root.find("#kpi-total-revenue").text(formatMoney(rev.total_revenue || 0));
		$root.find("#kpi-room-revenue").text(formatMoney(rev.room_revenue || 0));
		$root.find("#kpi-restaurant-revenue").text(formatMoney(rev.restaurant_revenue || 0));
		$root.find("#kpi-room-share").text(`${flt(rev.hotel_share_pct || 0, 1)}%`);
		$root.find("#kpi-restaurant-share").text(`${flt(rev.restaurant_share_pct || 0, 1)}%`);

		if (mtdKpis && mtdKpis.revenue) {
			$root.find("#kpi-mtd-total").text(formatMoney(mtdKpis.revenue.total_revenue || 0));
			$root.find("#kpi-mtd-room").text(formatMoney(mtdKpis.revenue.room_revenue || 0));
			$root.find("#kpi-mtd-restaurant").text(formatMoney(mtdKpis.revenue.restaurant_revenue || 0));
		}

		const hotel = kpis.hotel || {};
		$root.find("#kpi-occupancy-pct").text(`${flt(hotel.occupancy_pct || 0, 1)}%`);
		$root.find("#kpi-occupancy-rooms").text(
			__("{0} / {1} rooms occupied", [cint(hotel.occupied_rooms || 0), cint(hotel.total_rooms || 0)])
		);
		$root.find("#kpi-arrivals").text(cint(hotel.arrivals || 0));
		$root.find("#kpi-departures").text(cint(hotel.departures || 0));
		$root.find("#kpi-in-house").text(cint(hotel.in_house_guests || 0));

		const folios = hotel.outstanding_folios || {};
		$root.find("#kpi-outstanding-amount").text(formatMoney(folios.amount || 0));
		$root.find("#kpi-outstanding-count").text(__("{0} open folios", [cint(folios.count || 0)]));

		const rest = kpis.restaurant || {};
		$root.find("#kpi-bills-total").text(__("{0} bills", [cint(rest.bills_total || 0)]));
		const byType = rest.bills_by_type || {};
		const typeParts = Object.keys(byType).map(
			(k) => `${frappe.utils.escape_html(k)}: ${cint(byType[k])}`
		);
		$root.find("#kpi-bills-breakdown").text(typeParts.join(" | "));
		renderFoodCost(rest);
		renderTopItems(rest.top_selling_items || []);
		renderWeeklyRevenueChart(kpis.weekly_revenue_series || []);

		const accounts = kpis.accounts || {};
		const gst = accounts.gst_summary || {};
		$root.find("#kpi-money-received").text(formatMoney(accounts.money_received || 0));
		$root.find("#kpi-payables").text(formatMoney(accounts.payables || 0));
		$root.find("#kpi-gst-total").text(formatMoney(gst.total_gst || 0));
		$root.find("#kpi-gst-cgst").text(formatMoney(gst.cgst || 0));
		$root.find("#kpi-gst-sgst").text(formatMoney(gst.sgst || 0));
		$root.find("#kpi-gst-igst").text(formatMoney(gst.igst || 0));

		renderStaffProfitCentres(kpis.staff_by_profit_centre || {});
		renderAlerts(kpis);
	}

	function loadDashboard() {
		const startDate = $startInput.val() || today;
		const endDate = $endInput.val() || startDate;
		const $err = $root.find("#exec-error-state");
		$err.addClass("hidden").text("");

		if (endDate < startDate) {
			$err.removeClass("hidden").text(__("End date cannot be earlier than start date."));
			return;
		}

		$root.find("#exec-period-label").text(startDate === endDate ? startDate : `${startDate} to ${endDate}`);

		const periodReq = frappe.call({
			method: "executive_view.services.dashboard_service.get_executive_kpis",
			args: { start_date: startDate, end_date: endDate },
		});

		const mtdReq = frappe.call({
			method: "executive_view.services.dashboard_service.get_executive_kpis",
			args: { start_date: monthStart, end_date: today },
		});

		Promise.all([periodReq, mtdReq])
			.then(([periodRes, mtdRes]) => {
				renderKpis((periodRes && periodRes.message) || {}, (mtdRes && mtdRes.message) || {});
			})
			.catch((err) => {
				$err.removeClass("hidden").text(
					(err && err.message) || __("Unable to load Executive Dashboard metrics.")
				);
			});
	}

	$root.find(".exec-preset-btn").on("click", function () {
		const $btn = $(this);
		const preset = $btn.data("preset");
		$root.find(".exec-preset-btn").removeClass("active");
		$btn.addClass("active");

		if (preset === "today") {
			$startInput.val(today);
			$endInput.val(today);
		} else if (preset === "month") {
			$startInput.val(monthStart);
			$endInput.val(today);
		}
		loadDashboard();
	});

	$root.find("#exec-refresh-btn").on("click", loadDashboard);

	$root.on("click", ".exec-drilldown-btn", function () {
		const metricKey = $(this).data("metric");
		if (!hasDrilldownPermission(metricKey)) {
			frappe.msgprint(__("You do not have permission to view this detailed report."));
			return;
		}
		const target = DRILLDOWN_ROUTES[metricKey];
		if (target && target.report) {
			frappe.set_route("query-report", target.report);
		}
	});

	applyDrilldownPermissions();
	loadDashboard();
};
