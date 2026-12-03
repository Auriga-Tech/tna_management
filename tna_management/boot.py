# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt

import frappe


def boot_session(bootinfo):
	"""Tell the desk which doctypes get TNA buttons and fields."""
	try:
		settings = frappe.get_cached_doc("TNA Settings")
	except frappe.DoesNotExistError:
		return
	if not settings.enabled or frappe.session.user == "Guest":
		return
	bootinfo.tna_management = {
		"reference_doctypes": {
			r.reference_doctype: {
				"create_mode": r.create_mode,
				"granularity": r.granularity,
				"on_cancel": r.on_cancel,
			}
			for r in settings.reference_doctypes
			if r.enabled
		},
		"linked_doctypes": {
			r.linked_doctype: {"item_level": r.item_level, "items_field": r.items_field or "items"}
			for r in settings.linked_doctypes
			if r.enabled
		},
		"colors": {
			"On Track": settings.color_on_track,
			"At Risk": settings.color_at_risk,
			"Delayed": settings.color_delayed,
			"Completed On Time": settings.color_on_track,
			"Completed Late": settings.color_at_risk,
			"": settings.color_pending,
		},
	}
