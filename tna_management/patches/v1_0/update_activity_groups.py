# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt
"""Bring the default TNA Activity Groups to the nine-group set.

Renames "Order & Pre-production" to "Order & Planning" and "Packing & Logistics"
to "Packing & Shipping" (links on activities, templates and plans follow the
rename), creates the groups that are missing and sets the default sequence
and colour on them. Groups an administrator created are left alone.
"""

import frappe

from tna_management.setup.install import ACTIVITY_GROUPS, RENAMED_GROUPS


def execute():
	for old, new in RENAMED_GROUPS.items():
		if frappe.db.exists("TNA Activity Group", old) and not frappe.db.exists("TNA Activity Group", new):
			frappe.rename_doc("TNA Activity Group", old, new, force=True, show_alert=False)

	for name, seq, color in ACTIVITY_GROUPS:
		if frappe.db.exists("TNA Activity Group", name):
			frappe.db.set_value("TNA Activity Group", name, {"sequence": seq, "color": color})
		else:
			frappe.get_doc(
				{
					"doctype": "TNA Activity Group",
					"activity_group_name": name,
					"sequence": seq,
					"color": color,
				}
			).insert(ignore_permissions=True)
