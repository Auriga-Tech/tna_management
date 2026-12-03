# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt
"""TNA link fields on transactions, created only for the doctypes enabled under
*Progress From Documents* in TNA Settings, hidden when a doctype is switched off
and removed when the app is uninstalled."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

MODULE = "TNA Management"


def _header_fields(item_level):
	fields = [
		{"fieldname": "tna_section", "fieldtype": "Section Break", "label": "TNA", "collapsible": 1},
		{
			"fieldname": "tna_plan",
			"fieldtype": "Link",
			"label": "TNA Plan",
			"options": "TNA Plan",
			"no_copy": 1,
			"print_hide": 1,
			"ignore_user_permissions": 1,
			"description": "Optional. Blank: the plan is found through the document's own references.",
		},
	]
	if not item_level:
		fields.append(
			{
				"fieldname": "tna_plan_activity",
				"fieldtype": "Link",
				"label": "TNA Activity",
				"options": "TNA Plan Activity",
				"no_copy": 1,
				"print_hide": 1,
				"ignore_user_permissions": 1,
			}
		)
	return fields


def _row_fields():
	return [
		{"fieldname": "tna_section", "fieldtype": "Section Break", "label": "TNA", "collapsible": 1},
		{
			"fieldname": "tna_plan",
			"fieldtype": "Link",
			"label": "TNA Plan",
			"options": "TNA Plan",
			"no_copy": 1,
			"print_hide": 1,
			"ignore_user_permissions": 1,
		},
		{
			"fieldname": "tna_plan_activity",
			"fieldtype": "Link",
			"label": "TNA Activity",
			"options": "TNA Plan Activity",
			"no_copy": 1,
			"print_hide": 1,
			"ignore_user_permissions": 1,
		},
	]


def _place(doctype, fields):
	meta = frappe.get_meta(doctype)
	last = [df.fieldname for df in meta.fields if df.fieldname and not df.fieldname.startswith("tna_")]
	insert_after = last[-1] if last else None
	for f in fields:
		f["module"] = MODULE
		if insert_after:
			f["insert_after"] = insert_after
		insert_after = f["fieldname"]
	return fields


def sync(settings=None):
	settings = settings or frappe.get_single("TNA Settings")
	wanted = {}
	for row in settings.linked_doctypes:
		if not frappe.db.exists("DocType", row.linked_doctype):
			continue
		if row.enabled:
			wanted.setdefault(row.linked_doctype, []).extend(
				_place(row.linked_doctype, _header_fields(row.item_level))
			)
			if row.item_level:
				table = frappe.get_meta(row.linked_doctype).get_field(row.items_field or "items")
				if table and table.options:
					wanted.setdefault(table.options, []).extend(_place(table.options, _row_fields()))
	if wanted:
		create_custom_fields(wanted, ignore_validate=True, update=True)

	# hide fields on doctypes no longer enabled, unhide the rest
	enabled = set(wanted)
	for cf in frappe.get_all("Custom Field", filters={"module": MODULE}, fields=["name", "dt", "hidden"]):
		hide = 0 if cf.dt in enabled else 1
		if cf.hidden != hide:
			frappe.db.set_value("Custom Field", cf.name, "hidden", hide)
			frappe.clear_cache(doctype=cf.dt)


def remove_all():
	for name in frappe.get_all("Custom Field", filters={"module": MODULE}, pluck="name"):
		frappe.delete_doc("Custom Field", name, ignore_permissions=True, force=True)
