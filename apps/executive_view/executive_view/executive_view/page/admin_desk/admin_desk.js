frappe.pages["admin-desk"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({
		parent: wrapper,
		title: __("Administrative Desk"),
		single_column: true,
	});

	$(frappe.render_template("admin_desk", {})).appendTo(page.body);

	const QUICK_ACTION_ROUTES = {
		users_roles: ["List", "User"],
		rates_menu: ["List", "Item Price"],
		reports: ["executive-dashboard"],
	};

	const $root = $(page.body).find(".admin-desk");

	function formatMoney(value) {
		if (value === null || value === undefined) {
			return "";
		}
		return format_currency(value);
	}

	function renderApprovals(approvals) {
		const $list = $root.find("#admin-approvals-list");
		$list.empty();

		const pending = (approvals || []).filter((item) => item.status !== "Approved");
		$root.find("#admin-approvals-count").text(__("{0} pending", [pending.length]));

		if (!pending.length) {
			$list.append(`<p class="admin-empty-text">${__("No pending approvals.")}</p>`);
			return;
		}

		pending.forEach((item) => {
			const reqType = frappe.utils.escape_html(item.request_type || "");
			const reqId = frappe.utils.escape_html(item.request_id || "");
			const title = frappe.utils.escape_html(item.title || reqId);
			const requestedBy = frappe.utils.escape_html(item.requested_by || "");
			const amountText =
				item.amount && flt(item.amount) > 0 ? ` | ${formatMoney(item.amount)}` : "";
			const disabledAttr = item.can_approve === false ? "disabled" : "";

			$list.append(`
				<div class="admin-approval-row" data-request-type="${reqType}" data-request-id="${reqId}">
					<div class="admin-approval-info">
						<span class="admin-approval-type">${reqType}</span>
						<span class="admin-approval-title">${title}</span>
						<span class="admin-approval-meta">${requestedBy}${amountText}</span>
					</div>
					<button
						type="button"
						class="btn btn-sm admin-approve-btn"
						data-request-type="${reqType}"
						data-request-id="${reqId}"
						${disabledAttr}
					>${__("Approve")}</button>
				</div>
			`);
		});
	}

	function renderAlerts(alerts) {
		const lowStock = (alerts && alerts.low_stock) || [];
		const absentStaff = (alerts && alerts.absent_staff) || [];
		const backup = (alerts && alerts.nightly_backup_status) || {};

		const $lowStockList = $root.find("#admin-low-stock-list");
		$lowStockList.empty();
		if (!lowStock.length) {
			$lowStockList.append(
				`<li class="admin-alert-item admin-alert-ok">${__("All stock levels normal.")}</li>`
			);
		} else {
			lowStock.forEach((entry) => {
				const name = frappe.utils.escape_html(entry.item_name || entry.item_code || "");
				$lowStockList.append(
					`<li class="admin-alert-item">${__("{0}: qty {1} (reorder {2})", [name, entry.qty, entry.reorder_level])}</li>`
				);
			});
		}

		const $absentList = $root.find("#admin-absent-staff-list");
		$absentList.empty();
		if (!absentStaff.length) {
			$absentList.append(
				`<li class="admin-alert-item admin-alert-ok">${__("No unscheduled staff absences.")}</li>`
			);
		} else {
			absentStaff.forEach((entry) => {
				const emp = frappe.utils.escape_html(entry.employee_name || "");
				const dept = frappe.utils.escape_html(entry.department || "");
				$absentList.append(
					`<li class="admin-alert-item">${dept ? `${emp} (${dept})` : emp}</li>`
				);
			});
		}

		const statusText = String(backup.status || "OK");
		const statusLower = statusText.toLowerCase();
		const pillClass =
			statusLower === "ok"
				? "admin-backup-ok"
				: statusLower === "failed"
					? "admin-backup-fail"
					: "admin-backup-warn";
		const msg = frappe.utils.escape_html(backup.message || __("Nightly backup completed."));
		$root.find("#admin-backup-status").html(
			`<span class="admin-backup-pill ${pillClass}">${frappe.utils.escape_html(statusText)}</span>` +
				`<span class="admin-backup-msg">${msg}</span>`
		);

		const totalAlerts =
			lowStock.length + absentStaff.length + (statusLower === "ok" ? 0 : 1);
		$root.find("#admin-alerts-count").text(__("{0} alerts", [totalAlerts]));
	}

	function renderSummary(data) {
		const kpis = (data && data.kpis) || {};
		$root.find("#admin-kpi-arrivals").text(cint(kpis.arrivals_today || 0));
		$root.find("#admin-kpi-departures").text(cint(kpis.departures_today || 0));
		$root.find("#admin-kpi-open-orders").text(cint(kpis.open_restaurant_orders || 0));
		$root.find("#admin-kpi-ooo-rooms").text(cint(kpis.rooms_out_of_order || 0));

		renderApprovals((data && data.pending_approvals) || []);
		renderAlerts((data && data.alerts) || {});
	}

	function loadSummary() {
		const $err = $root.find("#admin-error-state");
		$err.addClass("hidden").text("");

		frappe
			.call({
				method: "executive_view.services.admin_desk_service.get_admin_desk_summary",
			})
			.then((res) => {
				renderSummary((res && res.message) || {});
			})
			.catch((err) => {
				$err.removeClass("hidden").text(
					(err && err.message) || __("Unable to load Administrative Desk summary.")
				);
			});
	}

	$root.on("click", ".admin-approve-btn", function () {
		const $btn = $(this);
		const requestType = $btn.data("request-type");
		const requestId = $btn.data("request-id");
		$btn.prop("disabled", true);

		frappe
			.call({
				method: "executive_view.services.admin_desk_service.approve_pending_request",
				args: {
					request_type: requestType,
					request_id: requestId,
				},
			})
			.then(() => {
				frappe.show_alert({
					message: __("{0} {1} approved.", [requestType, requestId]),
					indicator: "green",
				});
				loadSummary();
			})
			.catch((err) => {
				$btn.prop("disabled", false);
				frappe.msgprint((err && err.message) || __("Approval failed."));
			});
	});

	$root.on("click", ".admin-quick-action", function () {
		const action = $(this).data("action");
		const route = QUICK_ACTION_ROUTES[action];
		if (route) {
			frappe.set_route.apply(frappe, route);
		}
	});

	$root.find("#admin-refresh-btn").on("click", loadSummary);

	loadSummary();
};
