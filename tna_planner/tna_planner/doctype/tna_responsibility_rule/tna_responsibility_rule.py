# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class TNAResponsibilityRule(Document):
	def validate(self):
		seen = set()
		for row in self.items:
			if row.activity in seen:
				frappe.throw(_("Row {0}: {1} is listed twice.").format(row.idx, row.activity))
			seen.add(row.activity)
			if not row.owner_user and not row.owner_role:
				frappe.throw(
					_("Row {0}: set an Owner or an Owner Role for {1}.").format(row.idx, row.activity)
				)
		signature = sorted((c.field_name.strip(), c.field_value.strip()) for c in self.conditions)
		for other in frappe.get_all(
			"TNA Responsibility Rule",
			filters={"name": ["!=", self.name], "disabled": 0, "priority": self.priority or 0},
			pluck="name",
		):
			conds = frappe.get_all(
				"TNA Rule Condition",
				filters={"parent": other, "parenttype": self.doctype},
				fields=["field_name", "field_value"],
			)
			if sorted((c.field_name.strip(), c.field_value.strip()) for c in conds) == signature:
				frappe.throw(_("Rule {0} already has the same conditions and priority.").format(other))
