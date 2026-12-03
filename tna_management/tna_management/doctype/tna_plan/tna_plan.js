// Copyright (c) 2026, Auriga IT and contributors
// For license information, please see license.txt

const PLAN = "tna_management.tna_management.doctype.tna_plan.tna_plan";

frappe.ui.form.on("TNA Plan", {
	setup(frm) {
		frm.set_query("tna_template", () => ({ filters: { disabled: 0 } }));
		frm.set_query("responsibility_rule", () => ({ filters: { disabled: 0 } }));
		frm.set_query("reference_doctype", () => ({
			filters: {
				name: ["in", Object.keys(tna_management.config().reference_doctypes || {})],
			},
		}));
		frm.tna_view = "table";
	},

	onload(frm) {
		frappe.realtime.on("tna_plan_refresh", (data) => {
			if (data.plan === frm.doc.name && !frm.is_dirty()) frm.reload_doc();
		});
	},

	refresh(frm) {
		frm.set_intro("");
		set_indicator(frm);
		if (frm.is_new()) {
			frm.fields_dict.schedule_html.$wrapper.html(
				`<div class="text-muted small">${__(
					"Save to generate the activities from the template."
				)}</div>`
			);
			return;
		}
		add_buttons(frm);
		if (frm.doc.replan_required) {
			frm.set_intro(
				`${frappe.utils.escape_html(frm.doc.replan_reason || "")} ${__(
					"Use <b>Re-plan › Apply Forecast</b> to move them."
				)}`,
				"orange"
			);
		} else if (frm.doc.status === "Draft") {
			frm.set_intro(
				__("Review the schedule, then Activate to freeze the baseline and assign owners."),
				"blue"
			);
		}
		render_schedule(frm);
	},
});

function set_indicator(frm) {
	if (frm.is_new()) return;
	const health = frm.doc.health;
	if (health && !["Draft", "Cancelled", "On Hold"].includes(frm.doc.status)) {
		frm.page.set_indicator(__(health), tna_management.indicator(health));
	}
}

function call(frm, method, args, message) {
	return frappe
		.call({
			method: `${PLAN}.${method}`,
			args: { name: frm.doc.name, ...args },
			freeze: true,
			freeze_message: message,
		})
		.then(() => frm.reload_doc());
}

function add_buttons(frm) {
	const s = frm.doc.status;
	const can = frm.perm[0] && frm.perm[0].write;
	if (!can) return;
	if (s === "Draft") {
		frm.add_custom_button(
			__("Activate"),
			() => call(frm, "activate", {}, __("Activating...")),
			null
		).addClass("btn-primary");
	}
	if (["Draft", "Planned", "In Progress"].includes(s)) {
		frm.add_custom_button(__("Edit Schedule"), () => edit_schedule(frm), __("Re-plan"));
		frm.add_custom_button(__("Change Target Date"), () => change_target(frm), __("Re-plan"));
		frm.add_custom_button(__("Change Template"), () => change_template(frm), __("Re-plan"));
		if (s !== "Draft") {
			frm.add_custom_button(
				__("Apply Forecast"),
				() =>
					ask_reason(frm, __("Apply Forecast"), (reason) =>
						call(frm, "replan", { reason, use_forecast: 1 })
					),
				__("Re-plan")
			);
			frm.add_custom_button(
				__("Reschedule From Target"),
				() =>
					ask_reason(frm, __("Reschedule"), (reason) =>
						call(frm, "replan", { reason, use_forecast: 0 })
					),
				__("Re-plan")
			);
		}
	}
	if (["Planned", "In Progress"].includes(s)) {
		frm.add_custom_button(
			__("Put On Hold"),
			() =>
				ask_reason(frm, __("Put On Hold"), (reason) =>
					call(frm, "set_status", { action: "hold", reason })
				),
			__("Status")
		);
	}
	if (s === "On Hold") {
		frm.add_custom_button(
			__("Resume"),
			() => call(frm, "set_status", { action: "resume" }),
			__("Status")
		);
	}
	if (!["Cancelled", "Completed"].includes(s)) {
		frm.add_custom_button(
			__("Cancel Plan"),
			() =>
				ask_reason(frm, __("Cancel Plan"), (reason) =>
					call(frm, "set_status", { action: "cancel", reason })
				),
			__("Status")
		);
	}
	frm.add_custom_button(
		__("Activities"),
		() => frappe.set_route("List", "TNA Plan Activity", { tna_plan: frm.doc.name }),
		__("View")
	);
	frm.add_custom_button(
		__("Activity Log"),
		() => frappe.set_route("List", "TNA Activity Log", { tna_plan: frm.doc.name }),
		__("View")
	);
	frm.add_custom_button(
		__("Revisions"),
		() => frappe.set_route("List", "TNA Plan Revision", { tna_plan: frm.doc.name }),
		__("View")
	);
	if (frm.doc.reference_doctype && frm.doc.reference_name) {
		frm.add_custom_button(
			__(frm.doc.reference_doctype),
			() => frappe.set_route("Form", frm.doc.reference_doctype, frm.doc.reference_name),
			__("View")
		);
	}
}

function ask_reason(frm, title, fn) {
	const needs = frm.doc.status !== "Draft";
	frappe.prompt(
		{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: needs ? 1 : 0 },
		({ reason }) => fn(reason),
		title,
		__("Confirm")
	);
}

function change_target(frm) {
	frappe.prompt(
		[
			{
				fieldname: "target_date",
				fieldtype: "Date",
				label: __("New Target Date"),
				reqd: 1,
				default: frm.doc.target_date,
			},
			{
				fieldname: "reason",
				fieldtype: "Small Text",
				label: __("Reason"),
				reqd: frm.doc.status !== "Draft",
			},
		],
		(v) => call(frm, "set_target_date", v, __("Rescheduling...")),
		__("Change Target Date"),
		__("Reschedule")
	);
}

function change_template(frm) {
	frappe.prompt(
		[
			{
				fieldname: "tna_template",
				fieldtype: "Link",
				options: "TNA Template",
				label: __("New Template"),
				reqd: 1,
				get_query: () => ({
					filters: { disabled: 0, name: ["!=", frm.doc.tna_template] },
				}),
			},
			{
				fieldtype: "HTML",
				options: `<p class="text-muted small">${__(
					"Activities in both templates keep their progress. Removed activities that have started are cancelled, not deleted."
				)}</p>`,
			},
			{
				fieldname: "reason",
				fieldtype: "Small Text",
				label: __("Reason"),
				reqd: frm.doc.status !== "Draft",
			},
		],
		(v) => call(frm, "change_template", v, __("Rebuilding...")),
		__("Change Template"),
		__("Change")
	);
}

function edit_schedule(frm) {
	frappe.call(`${PLAN}.get_schedule`, { name: frm.doc.name }).then(({ message }) => {
		const rows = message.activities.filter(
			(a) => !["Skipped", "Cancelled"].includes(a.status)
		);
		const d = new frappe.ui.Dialog({
			title: __("Edit Schedule"),
			size: "extra-large",
			fields: [
				{
					fieldtype: "HTML",
					options: `<p class="text-muted small">${__(
						"Change durations, predecessors (e.g. 2, 3SS+1), offsets or owners. Dates are recalculated; started and finished activities keep theirs."
					)}</p>`,
				},
				{
					fieldname: "rows",
					fieldtype: "Table",
					cannot_add_rows: 1,
					cannot_delete_rows: 1,
					in_place_edit: 1,
					data: rows.map((a) => ({ ...a })),
					fields: [
						{ fieldname: "name", fieldtype: "Data", hidden: 1 },
						{
							fieldname: "sequence",
							fieldtype: "Int",
							label: __("Seq"),
							in_list_view: 1,
							read_only: 1,
							columns: 1,
						},
						{
							fieldname: "activity",
							fieldtype: "Data",
							label: __("Activity"),
							in_list_view: 1,
							read_only: 1,
							columns: 3,
						},
						{
							fieldname: "duration",
							fieldtype: "Int",
							label: __("Days"),
							in_list_view: 1,
							columns: 1,
						},
						{
							fieldname: "predecessors",
							fieldtype: "Data",
							label: __("Predecessors"),
							in_list_view: 1,
							columns: 2,
						},
						{
							fieldname: "offset_days",
							fieldtype: "Int",
							label: __("Offset"),
							in_list_view: 1,
							columns: 1,
						},
						{
							fieldname: "owner_user",
							fieldtype: "Link",
							options: "User",
							label: __("Owner"),
							in_list_view: 1,
							columns: 2,
						},
					],
				},
				{
					fieldname: "reason",
					fieldtype: "Small Text",
					label: __("Reason"),
					reqd: frm.doc.status !== "Draft",
					hidden: frm.doc.status === "Draft",
				},
			],
			primary_action_label: __("Recalculate"),
			primary_action(values) {
				const before = Object.fromEntries(rows.map((r) => [r.name, r]));
				const changed = values.rows
					.filter((r) => {
						const b = before[r.name];
						return ["duration", "predecessors", "offset_days", "owner_user"].some(
							(f) => (r[f] || "") != (b[f] || "")
						);
					})
					.map((r) => ({
						name: r.name,
						duration: r.duration,
						predecessors: r.predecessors || "",
						offset_days: r.offset_days || 0,
						owner_user: r.owner_user,
					}));
				if (!changed.length) {
					d.hide();
					return;
				}
				frappe
					.call({
						method: `${PLAN}.update_activities`,
						args: { name: frm.doc.name, rows: changed, reason: values.reason },
						freeze: true,
						freeze_message: __("Rescheduling..."),
					})
					.then(() => {
						d.hide();
						frm.reload_doc();
					});
			},
		});
		d.show();
	});
}

// ------------------------------------------------------------------ schedule view
function fmt(date) {
	return date ? frappe.datetime.str_to_user(date) : "";
}

function short(date) {
	if (!date) return "";
	const m = moment(date);
	return m.format(m.year() === moment().year() ? "DD MMM" : "DD MMM YY");
}

function span(a, b) {
	if (!a && !b) return `<span class="text-muted">—</span>`;
	return `${short(a)}${b && b !== a ? ` – ${short(b)}` : ""}`;
}

function product(frm) {
	const d = frm.doc;
	if (!d.item_image) return "";
	const name = frappe.utils.escape_html(d.item_name || d.item_code || "");
	return `<div class="d-flex align-items-center mb-3">${tna_management.thumb(d.item_image, 72)}
		<div><div class="font-weight-bold">${name}</div>
		<div class="text-muted small">${frappe.utils.escape_html(d.item_code || "")}</div></div></div>`;
}

function summary(frm, colors) {
	const d = frm.doc;
	const slack = d.slack_days || 0;
	const cards = [
		[__("Target"), short(d.target_date) || "—", ""],
		[__("Planned End"), short(d.planned_end_date) || "—", ""],
		[
			__("Projected End"),
			short(d.projected_end_date) || "—",
			d.projected_end_date && d.target_date && d.projected_end_date > d.target_date
				? colors["Delayed"]
				: "",
		],
		[
			__("Slack"),
			d.target_date ? `${slack > 0 ? "+" : ""}${slack} ${__("days")}` : "—",
			slack < 0 ? colors["Delayed"] : "",
		],
		[__("Progress"), `${Math.round(d.progress || 0)}%`, ""],
		[__("Done"), `${d.completed_count || 0} / ${d.activity_count || 0}`, ""],
	];
	return `<div class="tna-summary">${cards
		.map(
			([l, v, c]) =>
				`<div><div class="text-muted small">${l}</div><div class="tna-summary-value" ${
					c ? `style="color:${c}"` : ""
				}>${v}</div></div>`
		)
		.join("")}</div>`;
}

function render_schedule(frm) {
	const $wrap = frm.fields_dict.schedule_html.$wrapper;
	frappe.call(`${PLAN}.get_schedule`, { name: frm.doc.name }).then(({ message }) => {
		frm.tna_schedule = message;
		const colors = message.colors;
		const legend = ["On Track", "At Risk", "Delayed", ""]
			.map(
				(h) =>
					`<span><i style="background:${colors[h]}"></i>${
						h ? __(h) : __("Not Due")
					}</span>`
			)
			.join("");
		$wrap.html(`
			<div class="tna-schedule">
				${product(frm)}
				${summary(frm, colors)}
				<div class="tna-toolbar">
					<div class="tna-legend">${legend}<span><span class="tna-critical">●</span> ${__(
			"Critical path"
		)}</span><span>◆ ${__("Milestone")}</span></div>
					<div class="btn-group btn-group-sm">
						<button class="btn btn-default btn-xs ${
							frm.tna_view === "table" ? "active" : ""
						}" data-view="table">${__("Table")}</button>
						<button class="btn btn-default btn-xs ${
							frm.tna_view === "gantt" ? "active" : ""
						}" data-view="gantt">${__("Gantt")}</button>
					</div>
				</div>
				<div class="tna-body"></div>
			</div>`);
		$wrap.find("[data-view]").on("click", (e) => {
			frm.tna_view = $(e.currentTarget).data("view");
			render_schedule(frm);
		});
		const $body = $wrap.find(".tna-body");
		if (!message.activities.length) {
			$body.html(`<div class="empty">${__("No activities")}</div>`);
			return;
		}
		if (frm.tna_view === "gantt") render_gantt(frm, $body, message.activities);
		else render_table(frm, $body, message.activities);
	});
}

function render_table(frm, $body, acts) {
	const today = frappe.datetime.get_today();
	const rows = acts
		.map((a) => {
			const color = tna_management.health_color(a.health);
			const open = !tna_management.DONE.includes(a.status);
			const overdue = open && a.planned_end && a.planned_end < today;
			const slips = open && a.forecast_end && a.forecast_end > a.planned_end;
			const owner = a.owner_user ? frappe.user.full_name(a.owner_user) : "";
			return `<tr class="tna-row ${
				a.status === "Skipped" || a.status === "Cancelled" ? "text-muted" : ""
			}" data-name="${a.name}">
				<td class="tna-health" style="--tna-chip:${color}">${a.sequence}</td>
				<td class="tna-activity"><div class="tna-activity-name">${frappe.utils.escape_html(a.activity)}${
				a.is_critical_path
					? ` <span class="tna-critical" title="${__("Critical path")}">●</span>`
					: ""
			}${
				a.is_milestone
					? ` <span class="text-muted" title="${__("Milestone")}">◆</span>`
					: ""
			}</div>
					<div class="text-muted small">${frappe.utils.escape_html(owner)}</div></td>
				<td class="${overdue ? "tna-date-late" : ""}">${span(a.planned_start, a.planned_end)}</td>
				<td>${
					a.actual_start
						? span(a.actual_start, a.actual_end || "") + (a.actual_end ? "" : " – …")
						: `<span class="text-muted">—</span>`
				}</td>
				<td class="${slips ? "tna-date-late" : "text-muted"}">${
				open && a.forecast_end ? short(a.forecast_end) : ""
			}</td>
				<td>${tna_management.chip(a.health || a.status, a.health)}${
				a.health && a.status !== "Completed"
					? `<div class="small text-muted">${__(a.status)}${
							a.progress && open ? ` · ${Math.round(a.progress)}%` : ""
					  }</div>`
					: ""
			}</td>
				<td class="text-right">${
					a.delay_days ? `<span class="tna-date-late">+${a.delay_days}d</span>` : ""
				}</td>
				<td class="text-right tna-actions"></td>
			</tr>`;
		})
		.join("");
	$body.html(`<div class="tna-table-wrap"><table class="table">
		<thead><tr><th>#</th><th>${__("Activity")}</th><th>${__("Planned")}</th><th>${__("Actual")}</th>
		<th>${__("Forecast End")}</th><th>${__("Health")}</th><th class="text-right">${__(
		"Delay"
	)}</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>`);

	const live = ["Planned", "In Progress"].includes(frm.doc.status);
	$body.find("tr.tna-row").each((_, tr) => {
		const a = acts.find((x) => x.name === tr.dataset.name);
		const actions = live
			? tna_management
					.next_actions(a.status, a.completion_mode)
					.filter((s) => s !== "On Hold")
			: [];
		if (actions.length) {
			const label = (s) =>
				({ "In Progress": __("Start"), Completed: __("Complete"), Skipped: __("Skip") }[
					s
				] || __(s));
			const $btn = $(`<div class="dropdown">
				<button class="btn btn-xs btn-default dropdown-toggle" data-toggle="dropdown" data-bs-toggle="dropdown">${__(
					"Update"
				)}</button>
				<div class="dropdown-menu dropdown-menu-right">${actions
					.map((s) => `<a class="dropdown-item" data-status="${s}">${label(s)}</a>`)
					.join("")}</div></div>`);
			// Do not stop the click here: the dropdown opens through a handler on the document.
			// The row click below ignores clicks that come from this cell instead.
			$btn.find("[data-status]").on("click", (e) => {
				const status = e.currentTarget.dataset.status;
				if (status === "Send for Approval") {
					frappe.set_route("Form", "TNA Plan Activity", a.name);
					return;
				}
				tna_management.update_status(a, status, () => frm.reload_doc());
			});
			$(tr).find(".tna-actions").append($btn);
		}
		$(tr).on("click", (e) => {
			if ($(e.target).closest(".tna-actions").length) return;
			frappe.set_route("Form", "TNA Plan Activity", a.name);
		});
	});
}

function render_gantt(frm, $body, acts) {
	const tasks = acts
		.filter(
			(a) => a.planned_start && a.planned_end && !["Skipped", "Cancelled"].includes(a.status)
		)
		.map((a) => {
			const done = a.status === "Completed";
			const start =
				done && a.actual_start ? a.actual_start : a.forecast_start || a.planned_start;
			const end = done && a.actual_end ? a.actual_end : a.forecast_end || a.planned_end;
			const deps = (a.predecessors || "")
				.split(/[,;]/)
				.map((p) => parseInt(p, 10))
				.filter((n) => !isNaN(n))
				.map((seq) => acts.find((x) => x.sequence === seq))
				.filter(Boolean)
				.map((x) => x.name);
			return {
				id: a.name,
				name: a.activity,
				start,
				end,
				progress: done ? 100 : a.progress || 0,
				dependencies: deps.join(","),
				// one class only: some Gantt versions add it with classList.add(), which rejects spaces
				custom_class: a.health
					? `tna-${a.health.replace(/ /g, "-")}`
					: done
					? "tna-done"
					: "",
				_a: a,
			};
		});
	if (!tasks.length) {
		$body.html(`<div class="empty">${__("No dated activities")}</div>`);
		return;
	}
	$body.html(`<div class="tna-gantt"><svg></svg></div>`);
	load_gantt().then(() => {
		// eslint-disable-next-line no-undef
		new Gantt($body.find("svg")[0], tasks, {
			view_mode: span_days(tasks) > 45 ? "Week" : "Day",
			scroll_to: "today",
			bar_height: 22,
			readonly: true,
			popup_on: "hover",
			popup: ({ task, set_title, set_details }) => {
				const a = task._a;
				set_title(frappe.utils.escape_html(a.activity));
				set_details(
					[
						`${__("Planned")}: ${fmt(a.planned_start)} – ${fmt(a.planned_end)}`,
						a.baseline_end ? `${__("Baseline end")}: ${fmt(a.baseline_end)}` : "",
						a.actual_start
							? `${__("Actual")}: ${fmt(a.actual_start)} – ${
									fmt(a.actual_end) || "…"
							  }`
							: "",
						a.forecast_end && a.status !== "Completed"
							? `${__("Forecast end")}: ${fmt(a.forecast_end)}`
							: "",
						`${__(a.status)}${a.health ? " · " + __(a.health) : ""}`,
					]
						.filter(Boolean)
						.join("<br>")
				);
			},
			custom_popup_html: (task) => {
				const a = task._a;
				return `<div class="details-container p-2"><b>${frappe.utils.escape_html(
					a.activity
				)}</b><br>
						${__("Planned")}: ${fmt(a.planned_start)} – ${fmt(a.planned_end)}<br>
						${
							a.actual_start
								? `${__("Actual")}: ${fmt(a.actual_start)} – ${
										fmt(a.actual_end) || "…"
								  }<br>`
								: ""
						}
						${__(a.status)}${a.health ? " · " + __(a.health) : ""}</div>`;
			},
			on_click: (task) => frappe.set_route("Form", "TNA Plan Activity", task.id),
		});
	});
}

// Frappe 16 ships frappe-gantt 0.6 (frappe-gantt.min.js) in earlier releases and 1.x
// (frappe-gantt.umd.js) in later ones, so load whichever file the site has.
function load_gantt() {
	if (typeof Gantt !== "undefined") return Promise.resolve();
	const base = "/assets/frappe/node_modules/frappe-gantt/dist/";
	return fetch(`${base}frappe-gantt.umd.js`, { method: "HEAD" })
		.then((r) => r.ok)
		.catch(() => false)
		.then((has_umd) =>
			frappe.require([
				"assets/frappe/node_modules/frappe-gantt/dist/frappe-gantt.css",
				`assets/frappe/node_modules/frappe-gantt/dist/frappe-gantt.${
					has_umd ? "umd" : "min"
				}.js`,
			])
		);
}

function span_days(tasks) {
	const starts = tasks.map((t) => t.start).sort();
	const ends = tasks.map((t) => t.end).sort();
	return frappe.datetime.get_day_diff(ends[ends.length - 1], starts[0]);
}
