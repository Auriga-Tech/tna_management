// Copyright (c) 2026, Auriga IT and contributors
// For license information, please see license.txt

frappe.listview_settings["TNA Plan Activity"] = {
	add_fields: ["status", "health", "planned_end", "plan_status", "completion_mode", "activity"],
	hide_name_column: true,
	get_indicator(doc) {
		if (doc.health)
			return [
				__(doc.health),
				tna_management.indicator(doc.health),
				`health,=,${doc.health}`,
			];
		return [
			__(doc.status),
			tna_management.status_indicator(doc.status),
			`status,=,${doc.status}`,
		];
	},
	onload(listview) {
		listview.page.add_inner_button(__("My Activities"), () => {
			listview.filter_area.clear(false).then(() => {
				listview.filter_area.add([
					["TNA Plan Activity", "owner_user", "=", frappe.session.user],
					["TNA Plan Activity", "status", "not in", tna_management.DONE],
				]);
			});
		});
		listview.page.add_inner_button(__("Overdue"), () => {
			listview.filter_area.clear(false).then(() => {
				listview.filter_area.add([
					["TNA Plan Activity", "planned_end", "<", frappe.datetime.get_today()],
					["TNA Plan Activity", "status", "not in", tna_management.DONE],
					["TNA Plan Activity", "plan_status", "in", ["Planned", "In Progress"]],
				]);
			});
		});
		listview.page.add_actions_menu_item(
			__("Update Status"),
			() => bulk_update(listview),
			false
		);
	},
};

function bulk_update(listview) {
	const names = listview.get_checked_items(true);
	if (!names.length) {
		frappe.msgprint(__("Select activities first."));
		return;
	}
	const d = new frappe.ui.Dialog({
		title: __("Update {0} Activities", [names.length]),
		fields: [
			{
				fieldname: "status",
				fieldtype: "Select",
				label: __("Status"),
				reqd: 1,
				options: ["In Progress", "Completed", "Skipped", "On Hold"],
			},
			{
				fieldname: "actual_date",
				fieldtype: "Date",
				label: __("Date"),
				default: frappe.datetime.get_today(),
				depends_on: "eval:['In Progress','Completed'].includes(doc.status)",
			},
			{
				fieldname: "delay_reason",
				fieldtype: "Link",
				options: "TNA Delay Reason",
				label: __("Delay Reason (for late ones)"),
				depends_on: "eval:doc.status=='Completed'",
			},
			{ fieldname: "remarks", fieldtype: "Small Text", label: __("Remarks") },
		],
		primary_action_label: __("Update"),
		primary_action(values) {
			frappe
				.call({
					method: "tna_management.tna_management.doctype.tna_plan_activity.tna_plan_activity.bulk_set_status",
					args: { names, ...values },
					freeze: true,
				})
				.then(({ message }) => {
					d.hide();
					listview.refresh();
					if (message.failed.length) {
						frappe.msgprint({
							title: __("{0} updated, {1} not updated", [
								message.done.length,
								message.failed.length,
							]),
							message: message.failed
								.map(
									(f) => `<b>${f.name}</b>: ${frappe.utils.escape_html(f.error)}`
								)
								.join("<br>"),
							indicator: "orange",
						});
					} else {
						frappe.show_alert({
							message: __("{0} updated", [message.done.length]),
							indicator: "green",
						});
					}
				});
		},
	});
	d.show();
}
