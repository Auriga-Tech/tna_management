// Copyright (c) 2026, Auriga IT and contributors
// For license information, please see license.txt

const SETTINGS = "tna_management.tna_management.doctype.tna_settings.tna_settings";

frappe.ui.form.on("TNA Settings", {
	refresh(frm) {
		frm.add_custom_button(__("Load Industry Preset"), () => presets(frm));
		frm.add_custom_button(
			__("Responsibility Rules"),
			() => frappe.set_route("List", "TNA Responsibility Rule"),
			__("Go To")
		);
		frm.add_custom_button(
			__("Templates"),
			() => frappe.set_route("List", "TNA Template"),
			__("Go To")
		);
		frm.add_custom_button(
			__("Activities"),
			() => frappe.set_route("List", "TNA Activity"),
			__("Go To")
		);
		frm.set_query("reference_doctype", "reference_doctypes", () => ({
			filters: { istable: 0, issingle: 0 },
		}));
		frm.set_query("linked_doctype", "linked_doctypes", () => ({
			filters: { istable: 0, issingle: 0 },
		}));
	},
	after_save() {
		frappe.show_alert(
			{
				message: __("Reload the page for document buttons and fields to update."),
				indicator: "blue",
			},
			6
		);
	},
});

function presets(frm) {
	frappe.call(`${SETTINGS}.get_presets`).then(({ message }) => {
		const d = new frappe.ui.Dialog({
			title: __("Load Industry Preset"),
			fields: [
				{
					fieldname: "list",
					fieldtype: "HTML",
					options: message
						.map(
							(p) => `<div class="border rounded p-3 mb-3">
							<div class="d-flex justify-content-between align-items-center">
								<b>${frappe.utils.escape_html(p.title)}</b>
								${
									p.loaded
										? `<span class="indicator-pill green">${__(
												"Loaded"
										  )}</span>`
										: `<button class="btn btn-xs btn-primary" data-preset="${
												p.preset
										  }">${__("Load")}</button>`
								}
							</div>
							<p class="text-muted small mt-2 mb-1">${frappe.utils.escape_html(p.description)}</p>
							<div class="small">${__("Templates")}: ${p.templates
								.map(frappe.utils.escape_html)
								.join(", ")}</div>
						</div>`
						)
						.join(""),
				},
				{
					fieldtype: "HTML",
					options: `<p class="text-muted small">${__(
						"Presets add activities, checklists and templates you can then edit. Existing records with the same names are left as they are."
					)}</p>`,
				},
			],
		});
		d.$wrapper.on("click", "[data-preset]", (e) => {
			frappe
				.call({
					method: `${SETTINGS}.load_preset`,
					args: { preset: e.currentTarget.dataset.preset },
					freeze: true,
				})
				.then(({ message }) => {
					d.hide();
					frappe.msgprint(
						__("Added {0} activities and {1} templates.", [
							message.activities,
							message.templates,
						])
					);
				});
		});
		d.show();
	});
}
