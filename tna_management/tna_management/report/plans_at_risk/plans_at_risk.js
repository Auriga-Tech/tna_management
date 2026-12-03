// Copyright (c) 2026, Auriga IT and contributors
// For license information, please see license.txt

frappe.query_reports["Plans at Risk"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
		},
		{ fieldname: "party", label: __("Customer / Supplier"), fieldtype: "Data" },
		{ fieldname: "plan_owner", label: __("Plan Owner"), fieldtype: "Link", options: "User" },
	],
	formatter(value, row, column, data, default_formatter) {
		const out = default_formatter(value, row, column, data);
		if (column.fieldname === "health" && value) return tna_management.chip(value, value);
		if (column.fieldname === "item_code" && data) return tna_management.thumb(data.item_image) + out;
		if (column.fieldname === "slip_days" && value > 0)
			return `<span class="text-danger font-weight-bold">+${out}</span>`;
		return out;
	},
};
