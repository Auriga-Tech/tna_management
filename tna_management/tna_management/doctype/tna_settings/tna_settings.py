# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint


class TNASettings(Document):
	def validate(self):
		self.validate_reference_doctypes()
		self.validate_linked_doctypes()
		self.validate_numbers()

	def validate_reference_doctypes(self):
		seen = set()
		for row in self.reference_doctypes:
			if row.reference_doctype in seen:
				frappe.throw(
					_("Row {0}: {1} is listed twice under Plan Sources.").format(
						row.idx, row.reference_doctype
					)
				)
			seen.add(row.reference_doctype)
			meta = frappe.get_meta(row.reference_doctype)
			if row.granularity != "Document":
				table = meta.get_field(row.items_field or "items")
				if not table or table.fieldtype != "Table":
					frappe.throw(
						_("Row {0}: {1} has no child table called {2}.").format(
							row.idx, row.reference_doctype, row.items_field
						)
					)
			for field in ("start_date_field", "party_field", "party_reference_field"):
				value = row.get(field)
				if value and not meta.has_field(value):
					frappe.throw(
						_("Row {0}: {1} has no field {2}.").format(row.idx, row.reference_doctype, value)
					)

	def validate_linked_doctypes(self):
		seen = set()
		for row in self.linked_doctypes:
			if row.linked_doctype in seen:
				frappe.throw(
					_("Row {0}: {1} is listed twice under Progress From Documents.").format(
						row.idx, row.linked_doctype
					)
				)
			seen.add(row.linked_doctype)
			meta = frappe.get_meta(row.linked_doctype)
			if meta.istable or meta.issingle:
				frappe.throw(
					_("Row {0}: {1} must be a regular document type.").format(row.idx, row.linked_doctype)
				)
			if row.trigger_event == "Submit" and not meta.is_submittable:
				row.trigger_event = "Save"
			if row.item_level:
				table = meta.get_field(row.items_field or "items")
				if not table or table.fieldtype != "Table":
					frappe.throw(
						_(
							"Row {0}: {1} has no child table called {2}. Untick Link Per Line or fix the field."
						).format(row.idx, row.linked_doctype, row.items_field)
					)

	def validate_numbers(self):
		if not 0 <= cint(self.digest_hour) <= 23:
			frappe.throw(_("Digest Hour must be between 0 and 23."))
		for row in self.escalation_levels:
			if row.notify == "Role" and not row.role:
				frappe.throw(_("Escalation row {0}: choose a Role.").format(row.idx))
			if row.notify == "User" and not row.user:
				frappe.throw(_("Escalation row {0}: choose a User.").format(row.idx))

	def on_update(self):
		from tna_management.setup import custom_fields

		custom_fields.sync(self)
		frappe.local.tna_linked_config = None
		frappe.clear_cache()


@frappe.whitelist()
def load_preset(preset):
	frappe.only_for(("System Manager", "TNA Manager"))
	from tna_management.setup.presets import load

	return load(preset)


@frappe.whitelist()
def get_presets():
	from tna_management.setup.presets import available

	return available()
