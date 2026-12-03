// Copyright (c) 2026, Auriga IT and contributors
// For license information, please see license.txt

frappe.listview_settings["TNA Plan"] = {
	add_fields: ["status", "health", "progress", "target_date", "projected_end_date"],
	get_indicator(doc) {
		if (doc.health && ["Planned", "In Progress", "Completed"].includes(doc.status)) {
			return [
				__(doc.health),
				tna_management.indicator(doc.health),
				`health,=,${doc.health}`,
			];
		}
		return [
			__(doc.status),
			tna_management.status_indicator(doc.status),
			`status,=,${doc.status}`,
		];
	},
	formatters: {
		progress(value) {
			return `${Math.round(value || 0)}%`;
		},
	},
};
