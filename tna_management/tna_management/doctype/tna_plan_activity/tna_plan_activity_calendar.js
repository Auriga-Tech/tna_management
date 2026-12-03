// Copyright (c) 2026, Auriga IT and contributors
// For license information, please see license.txt

frappe.views.calendar["TNA Plan Activity"] = {
	field_map: {
		start: "planned_start",
		end: "planned_end",
		id: "name",
		title: "activity",
		allDay: "allDay",
		progress: "progress",
		color: "color",
	},
	gantt: true,
	order_by: "planned_start",
	filters: [
		{ fieldtype: "Link", fieldname: "tna_plan", options: "TNA Plan", label: __("TNA Plan") },
		{ fieldtype: "Link", fieldname: "owner_user", options: "User", label: __("Owner") },
		{ fieldtype: "Link", fieldname: "party", options: "Customer", label: __("Customer") },
	],
	get_events_method:
		"tna_management.tna_management.doctype.tna_plan_activity.tna_plan_activity.get_events",
};
