// Copyright (c) 2026, Auriga IT and contributors
// For license information, please see license.txt

frappe.provide("tna_management");

const DONE = ["Completed", "Skipped", "Cancelled"];

tna_management.thumb = (url, size = 28) =>
	url
		? `<img src="${frappe.utils.escape_html(encodeURI(url))}" alt="" loading="lazy" style="width:${size}px;height:${size}px;object-fit:cover;border-radius:6px;margin-right:8px;vertical-align:middle">`
		: "";

tna_management.config = () => (frappe.boot && frappe.boot.tna_management) || {};

tna_management.health_color = (health) => {
	const colors = tna_management.config().colors || {};
	return colors[health || ""] || "#9e9e9e";
};

tna_management.indicator = (health) =>
	({
		"On Track": "green",
		"At Risk": "orange",
		Delayed: "red",
		"Completed On Time": "green",
		"Completed Late": "orange",
	}[health] || "gray");

tna_management.status_indicator = (status) =>
	({
		Draft: "gray",
		Planned: "blue",
		"In Progress": "orange",
		Completed: "green",
		"On Hold": "yellow",
		Cancelled: "red",
		"Not Started": "gray",
		"Pending Approval": "purple",
		Rejected: "red",
		Skipped: "light-gray",
	}[status] || "gray");

tna_management.chip = (text, health) => {
	const color = tna_management.health_color(health);
	return `<span class="tna-chip" style="--tna-chip:${color}">${frappe.utils.escape_html(
		__(text || "—")
	)}</span>`;
};

// ------------------------------------------------------------------ quick status update
// Opens a small dialog that asks only for what the move needs: a date, remarks,
// and a delay reason when the activity is late.
tna_management.update_status = (activity, status, callback) => {
	const late =
		status === "Completed" &&
		activity.planned_end &&
		frappe.datetime.get_today() > activity.planned_end;
	const fields = [];
	if (["In Progress", "Completed"].includes(status)) {
		fields.push({
			fieldname: "actual_date",
			fieldtype: "Date",
			label: status === "Completed" ? __("Completed On") : __("Started On"),
			default: frappe.datetime.get_today(),
			reqd: 1,
		});
	}
	if (late) {
		fields.push(
			{
				fieldname: "delay_reason",
				fieldtype: "Link",
				options: "TNA Delay Reason",
				label: __("Delay Reason"),
				get_query: () => ({ filters: { disabled: 0 } }),
			},
			{ fieldname: "delay_remarks", fieldtype: "Small Text", label: __("Delay Remarks") }
		);
	}
	fields.push({
		fieldname: "remarks",
		fieldtype: "Small Text",
		label: status === "Skipped" ? __("Why is it skipped?") : __("Remarks"),
		reqd: status === "Skipped" ? 1 : 0,
	});
	const d = new frappe.ui.Dialog({
		title: __("{0}: {1}", [__(status), activity.activity]),
		fields,
		primary_action_label: __(status === "Completed" ? "Complete" : "Update"),
		primary_action(values) {
			frappe
				.call({
					method: "tna_management.tna_management.doctype.tna_plan_activity.tna_plan_activity.set_status",
					args: { name: activity.name, status, ...values },
					freeze: true,
				})
				.then(() => {
					d.hide();
					frappe.show_alert({ message: __("Updated"), indicator: "green" });
					callback && callback();
				});
		},
	});
	d.show();
};

tna_management.next_actions = (status, mode) => {
	switch (status) {
		case "Not Started":
			return mode === "Approval"
				? ["In Progress", "Send for Approval", "Skipped", "On Hold"]
				: ["In Progress", "Completed", "Skipped", "On Hold"];
		case "In Progress":
			return mode === "Approval"
				? ["Send for Approval", "On Hold"]
				: ["Completed", "On Hold"];
		case "Rejected":
			return ["Send for Approval", "On Hold"];
		case "On Hold":
			return ["In Progress"];
		default:
			return [];
	}
};

// ------------------------------------------------------------------ create plans from a source
tna_management.create_plans_dialog = (frm) => {
	frappe
		.call("tna_management.integrations.reference.get_plan_lines", {
			reference_doctype: frm.doctype,
			reference_name: frm.doc.name,
		})
		.then(({ message }) => {
			const lines = message.lines;
			const open = lines.filter((l) => !l.existing_plan);
			if (!open.length) {
				frappe.msgprint(__("Every line already has a TNA Plan."));
				return;
			}
			const per = {
				Line: __("one plan per line"),
				"Item Template": __("one plan per item template"),
				"Item Group": __("one plan per item group"),
				Document: __("one plan for the document"),
			}[message.granularity];
			const d = new frappe.ui.Dialog({
				title: __("Create TNA Plans"),
				size: "extra-large",
				fields: [
					{
						fieldtype: "HTML",
						options: `<p class="text-muted small">${__(
							"Pick a template for each line to plan ({0}). Lines left blank are skipped.",
							[per]
						)}</p>`,
					},
					{
						fieldname: "lines",
						fieldtype: "Table",
						cannot_add_rows: 1,
						cannot_delete_rows: 0,
						in_place_edit: 1,
						data: open.map((l) => ({
							key: l.key,
							item: l.item_code || l.item_group || frm.doc.name,
							item_name: l.item_name,
							qty: l.qty,
							target_date: l.target_date,
							tna_template: l.tna_template,
						})),
						fields: [
							{ fieldname: "key", fieldtype: "Data", hidden: 1 },
							{
								fieldname: "item",
								fieldtype: "Data",
								label: __("Item"),
								in_list_view: 1,
								read_only: 1,
								columns: 3,
							},
							{
								fieldname: "qty",
								fieldtype: "Float",
								label: __("Qty"),
								in_list_view: 1,
								read_only: 1,
								columns: 1,
							},
							{
								fieldname: "target_date",
								fieldtype: "Date",
								label: __("Target"),
								in_list_view: 1,
								read_only: 1,
								columns: 2,
							},
							{
								fieldname: "tna_template",
								fieldtype: "Link",
								options: "TNA Template",
								label: __("TNA Template"),
								in_list_view: 1,
								columns: 4,
								get_query: () => ({ filters: { disabled: 0 } }),
							},
						],
					},
					{
						fieldname: "activate",
						fieldtype: "Check",
						label: __("Activate now (freeze baseline and assign owners)"),
						default: 1,
					},
				],
				primary_action_label: __("Create"),
				primary_action(values) {
					const chosen = (values.lines || []).filter((l) => l.tna_template);
					if (!chosen.length) {
						frappe.msgprint(__("Choose a template for at least one line."));
						return;
					}
					frappe
						.call({
							method: "tna_management.integrations.reference.create_plans",
							args: {
								reference_doctype: frm.doctype,
								reference_name: frm.doc.name,
								lines: chosen.map((l) => ({
									key: l.key,
									tna_template: l.tna_template,
								})),
								activate: values.activate,
							},
							freeze: true,
							freeze_message: __("Scheduling..."),
						})
						.then(({ message }) => {
							d.hide();
							frappe.show_alert({
								message: __("{0} plan(s) created, {1} skipped", [
									message.created.length,
									message.skipped.length,
								]),
								indicator: "green",
							});
							frm.reload_doc();
						});
				},
			});
			d.show();
		});
};

tna_management.show_plans = (frm) => {
	frappe.set_route("List", "TNA Plan", {
		reference_doctype: frm.doctype,
		reference_name: frm.doc.name,
	});
};

tna_management.cancel_plans = (frm) => {
	frappe.prompt(
		{ fieldname: "reason", fieldtype: "Small Text", label: __("Reason"), reqd: 1 },
		({ reason }) =>
			frappe
				.call("tna_management.integrations.reference.cancel_plans", {
					reference_doctype: frm.doctype,
					reference_name: frm.doc.name,
					reason,
				})
				.then(({ message }) => {
					frappe.show_alert({
						message: __("{0} plan(s) cancelled", [message]),
						indicator: "orange",
					});
					frm.reload_doc();
				}),
		__("Cancel TNA Plans"),
		__("Cancel Plans")
	);
};

function setup_reference_doctype(doctype, cfg) {
	frappe.ui.form.on(doctype, {
		refresh(frm) {
			if (frm.doc.docstatus !== 1 || !frappe.model.can_read("TNA Plan")) return;
			const group = __("TNA");
			frappe
				.call("tna_management.integrations.reference.get_plans", {
					reference_doctype: frm.doctype,
					reference_name: frm.doc.name,
				})
				.then(({ message: plans }) => {
					if (frappe.model.can_create("TNA Plan")) {
						frm.add_custom_button(
							__("Create Plans"),
							() => tna_management.create_plans_dialog(frm),
							group
						);
					}
					if (plans.length) {
						frm.add_custom_button(
							__("View Plans ({0})", [plans.length]),
							() => tna_management.show_plans(frm),
							group
						);
						const open = plans.filter(
							(p) => !["Cancelled", "Completed"].includes(p.status)
						);
						if (open.length && frappe.model.can_write("TNA Plan")) {
							frm.add_custom_button(
								__("Cancel Plans"),
								() => tna_management.cancel_plans(frm),
								group
							);
						}
						const late = plans.filter((p) => p.health === "Delayed").length;
						const risk = plans.filter((p) => p.health === "At Risk").length;
						if (late || risk) {
							frm.dashboard.add_comment(
								__("TNA: {0} plan(s) delayed, {1} at risk.", [late, risk]),
								late ? "red" : "orange",
								true
							);
						}
					}
				});
		},
		on_submit(frm) {
			if (cfg.create_mode === "Prompt On Submit" && frappe.model.can_create("TNA Plan")) {
				tna_management.create_plans_dialog(frm);
			}
		},
	});
}

function activity_query(doctype, plan) {
	return {
		query: "tna_management.integrations.linking.get_open_activities",
		filters: { tna_plan: plan || "", linked_doctype: doctype },
	};
}

function setup_linked_doctype(doctype, cfg) {
	frappe.ui.form.on(doctype, {
		setup(frm) {
			frm.set_query("tna_plan", () => ({
				filters: { status: ["in", ["Planned", "In Progress", "On Hold"]] },
			}));
			if (!cfg.item_level) {
				frm.set_query("tna_plan_activity", (doc) => activity_query(doctype, doc.tna_plan));
			} else {
				frm.set_query("tna_plan", cfg.items_field, () => ({
					filters: { status: ["in", ["Planned", "In Progress", "On Hold"]] },
				}));
				frm.set_query("tna_plan_activity", cfg.items_field, (doc, cdt, cdn) =>
					activity_query(doctype, locals[cdt][cdn].tna_plan || doc.tna_plan)
				);
			}
		},
	});
}

tna_management.init = () => {
	if (tna_management._ready) return;
	const cfg = tna_management.config();
	if (!cfg.reference_doctypes) return;
	tna_management._ready = true;
	Object.entries(cfg.reference_doctypes).forEach(([dt, c]) => setup_reference_doctype(dt, c));
	Object.entries(cfg.linked_doctypes || {}).forEach(([dt, c]) => setup_linked_doctype(dt, c));
};

tna_management.DONE = DONE;
tna_management.init();
$(document).on("app_ready", () => tna_management.init());
