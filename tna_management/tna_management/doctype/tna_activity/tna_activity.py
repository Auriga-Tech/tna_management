# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class TNAActivity(Document):
	def validate(self):
		if self.completion_mode == "Linked Document":
			if not self.linked_doctype:
				frappe.throw(_("Choose the Linked DocType that completes this activity."))
			enabled = {
				r.linked_doctype for r in frappe.get_cached_doc("TNA Settings").linked_doctypes if r.enabled
			}
			if self.linked_doctype not in enabled:
				frappe.msgprint(
					_(
						"{0} is not enabled under Progress From Documents in TNA Settings, so it will not progress this activity until you enable it."
					).format(self.linked_doctype),
					indicator="orange",
				)
		else:
			self.linked_doctype = None
			self.match_condition = None
			self.auto_complete_if_exists = 0
		if self.match_condition:
			try:
				compile(self.match_condition, "<match_condition>", "eval")
			except SyntaxError as e:
				frappe.throw(_("Match Condition is not a valid expression: {0}").format(e))
		if self.completion_mode == "Checklist" and not self.checklist_template:
			frappe.throw(_("Choose the Checklist for a checklist activity."))
		if self.completion_mode == "Custom Handler":
			handlers = frappe.get_hooks("tna_completion_handlers") or []
			if self.custom_handler not in handlers:
				frappe.throw(
					_("{0} is not registered in any app's tna_completion_handlers hook.").format(
						self.custom_handler or _("The handler")
					)
				)
