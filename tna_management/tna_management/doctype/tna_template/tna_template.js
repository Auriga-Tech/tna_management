// Copyright (c) 2026, Auriga IT and contributors
// For license information, please see license.txt

frappe.ui.form.on("TNA Template", {
	setup(frm) {
		frm.set_query("activity", "activities", () => ({ filters: { disabled: 0 } }));
	},
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("Preview Schedule"), () => preview(frm));
		frm.add_custom_button(__("Plans Using It"), () =>
			frappe.set_route("List", "TNA Plan", { tna_template: frm.doc.name })
		);
	},
});

frappe.ui.form.on("TNA Template Activity", {
	activity(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.activity) return;
		frappe.db
			.get_value("TNA Activity", row.activity, ["default_duration", "default_owner_role"])
			.then(({ message }) => {
				if (!row.duration || row.duration === 1)
					frappe.model.set_value(cdt, cdn, "duration", message.default_duration || 1);
				if (!row.owner_role && message.default_owner_role)
					frappe.model.set_value(cdt, cdn, "owner_role", message.default_owner_role);
			});
		if (!row.sequence) {
			const max = Math.max(0, ...frm.doc.activities.map((r) => r.sequence || 0));
			frappe.model.set_value(cdt, cdn, "sequence", max + 1);
		}
	},
});

function preview(frm) {
	const d = new frappe.ui.Dialog({
		title: __("Preview Schedule"),
		size: "large",
		fields: [
			{
				fieldname: "direction",
				fieldtype: "Select",
				label: __("Direction"),
				options: ["Backward", "Forward"],
				default: frm.doc.scheduling_direction || "Backward",
			},
			{
				fieldname: "target_date",
				fieldtype: "Date",
				label: __("Target Date"),
				default: frappe.datetime.add_days(frappe.datetime.get_today(), 90),
				depends_on: "eval:doc.direction=='Backward'",
			},
			{
				fieldname: "start_date",
				fieldtype: "Date",
				label: __("Start Date"),
				default: frappe.datetime.get_today(),
				depends_on: "eval:doc.direction=='Forward'",
			},
			{ fieldname: "cb", fieldtype: "Column Break" },
			{
				fieldname: "qty",
				fieldtype: "Float",
				label: __("Order Quantity"),
				description: __("For per-quantity durations"),
			},
			{ fieldname: "sb", fieldtype: "Section Break" },
			{ fieldname: "result", fieldtype: "HTML" },
		],
		primary_action_label: __("Calculate"),
		primary_action(values) {
			frappe
				.call("tna_management.tna_management.doctype.tna_template.tna_template.preview", {
					template: frm.doc.name,
					...values,
				})
				.then(({ message }) => {
					const f = (x) => frappe.datetime.str_to_user(x);
					const rows = message.rows
						.map(
							(r) => `<tr><td>${r.sequence}</td><td>${frappe.utils.escape_html(
								r.activity
							)}${r.critical ? ' <span class="tna-critical">●</span>' : ""}</td>
						<td>${r.duration}</td><td>${f(r.start)}</td><td>${f(r.end)}</td><td class="text-right">${
								r.float
							}</td></tr>`
						)
						.join("");
					d.fields_dict.result.$wrapper.html(`
					<p><b>${f(message.start)} – ${f(message.end)}</b> <span class="text-muted">(${__(
						"● = critical path"
					)})</span></p>
					<div class="tna-schedule tna-preview"><div class="tna-table-wrap"><table class="table">
					<thead><tr><th>#</th><th>${__("Activity")}</th><th>${__("Days")}</th><th>${__(
						"Start"
					)}</th><th>${__("End")}</th><th class="text-right">${__(
						"Float"
					)}</th></tr></thead>
					<tbody>${rows}</tbody></table></div></div>`);
				});
		},
	});
	d.show();
}
