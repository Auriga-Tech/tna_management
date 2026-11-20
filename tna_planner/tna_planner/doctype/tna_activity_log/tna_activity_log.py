# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class TNAActivityLog(Document):
	def validate(self):
		if not self.is_new():
			frappe.throw(_("TNA Activity Log entries cannot be changed."))
