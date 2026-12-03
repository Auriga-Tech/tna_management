// Copyright (c) 2026, Auriga IT and contributors
// For license information, please see license.txt

frappe.query_reports["Delay Analysis"] = {
	filters: [
		{
			fieldname: "group_by",
			label: __("Group By"),
			fieldtype: "Select",
			options: [
				"Activity",
				"Activity Group",
				"Owner",
				"Delay Reason",
				"Delay Responsibility",
				"Party",
				"Plan Owner",
			],
			default: "Activity",
			reqd: 1,
		},
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
		},
		{
			fieldname: "from_date",
			label: __("Planned End From"),
			fieldtype: "Date",
			default: frappe.datetime.add_months(frappe.datetime.get_today(), -3),
		},
		{
			fieldname: "to_date",
			label: __("Planned End To"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
		},
		{
			fieldname: "activity_group",
			label: __("Activity Group"),
			fieldtype: "Link",
			options: "TNA Activity Group",
		},
		{ fieldname: "owner_user", label: __("Owner"), fieldtype: "Link", options: "User" },
		{ fieldname: "party", label: __("Customer / Supplier"), fieldtype: "Data" },
	],
};
