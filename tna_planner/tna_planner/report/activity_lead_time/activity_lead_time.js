// Copyright (c) 2026, Auriga IT and contributors
// For license information, please see license.txt

frappe.query_reports["Activity Lead Time"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
		},
		{
			fieldname: "from_date",
			label: __("Completed From"),
			fieldtype: "Date",
			default: frappe.datetime.add_months(frappe.datetime.get_today(), -6),
		},
		{
			fieldname: "to_date",
			label: __("Completed To"),
			fieldtype: "Date",
			default: frappe.datetime.get_today(),
		},
		{
			fieldname: "tna_template",
			label: __("Template"),
			fieldtype: "Link",
			options: "TNA Template",
		},
		{
			fieldname: "activity_group",
			label: __("Activity Group"),
			fieldtype: "Link",
			options: "TNA Activity Group",
		},
	],
	formatter(value, row, column, data, default_formatter) {
		const out = default_formatter(value, row, column, data);
		if (column.fieldname === "variance" && value > 0)
			return `<span class="text-danger">+${out}</span>`;
		if (column.fieldname === "variance" && value < 0)
			return `<span class="text-success">${out}</span>`;
		return out;
	},
};
