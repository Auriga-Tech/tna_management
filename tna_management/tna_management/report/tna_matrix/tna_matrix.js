// Copyright (c) 2026, Auriga IT and contributors
// For license information, please see license.txt

frappe.query_reports["TNA Matrix"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
		},
		{ fieldname: "party", label: __("Customer / Supplier"), fieldtype: "Data" },
		{ fieldname: "reference_name", label: __("Reference"), fieldtype: "Data" },
		{
			fieldname: "tna_template",
			label: __("Template"),
			fieldtype: "Link",
			options: "TNA Template",
		},
		{
			fieldname: "health",
			label: __("Health"),
			fieldtype: "Select",
			options: ["", "On Track", "At Risk", "Delayed"],
		},
		{ fieldname: "plan_owner", label: __("Plan Owner"), fieldtype: "Link", options: "User" },
		{ fieldname: "from_date", label: __("Target From"), fieldtype: "Date" },
		{ fieldname: "to_date", label: __("Target To"), fieldtype: "Date" },
		{ fieldname: "include_closed", label: __("Include Completed"), fieldtype: "Check" },
	],
	formatter(value, row, column, data, default_formatter) {
		const formatted = default_formatter(value, row, column, data);
		if (!data) return formatted;
		if (column.fieldname === "item_code") return tna_management.thumb(data.item_image) + formatted;
		if (column.fieldname === "health" && value) return tna_management.chip(value, value);
		if (column.fieldname && column.fieldname.startsWith("a_")) {
			const status = data[`${column.fieldname}_s`];
			if (!status) return "";
			if (status === "Skipped") return `<span class="text-muted">${__("Skipped")}</span>`;
			const color = tna_management.health_color(data[`${column.fieldname}_h`]);
			const done = status === "Completed" ? "✓ " : "";
			const m = value ? moment(value) : null;
			const text = m ? m.format(m.year() === moment().year() ? "DD MMM" : "DD MMM YY") : "";
			const title = `${__(status)} · ${__("Planned")} ${frappe.datetime.str_to_user(
				data[`${column.fieldname}_p`] || ""
			)}`;
			return `<span title="${frappe.utils.escape_html(
				title
			)}" style="display:block;padding:0 6px;border-radius:4px;background:color-mix(in srgb, ${color} 18%, transparent);color:${color};font-weight:500">${done}${text}</span>`;
		}
		return formatted;
	},
};
