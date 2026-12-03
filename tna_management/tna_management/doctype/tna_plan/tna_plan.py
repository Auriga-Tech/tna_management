# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from tna_management import item_images, plan_service
from tna_management.utils import get_settings, is_manager, is_planner


class TNAPlan(Document):
	def before_insert(self):
		self.company = (
			self.company or get_settings().default_company or frappe.defaults.get_user_default("Company")
		)
		if self.tna_template:
			plan_service.apply_template_defaults(self)

	def after_insert(self):
		if self.tna_template:
			plan_service.build_new_plan(self)
			plan_service.refresh_plan(self.name)

	def validate(self):
		if not self.tna_template:
			frappe.throw(_("Choose a TNA Template."))
		self.set_item_details()
		self.set_title()
		if self.start_date and self.target_date and getdate(self.target_date) < getdate(self.start_date):
			frappe.throw(_("Target Date cannot be before Start Date."))
		if self.scheduling_direction == "Backward" and not self.target_date:
			frappe.throw(_("A backward plan needs a Target Date."))
		if self.scheduling_direction == "Forward" and not (self.start_date or self.order_date):
			self.start_date = getdate()
		if self.reference_doctype and self.reference_name:
			self.check_duplicate()

	def set_item_details(self):
		if self.item_code:
			item = frappe.get_cached_value(
				"Item", self.item_code, ["variant_of", "item_group", "stock_uom"], as_dict=True
			)
			self.variant_of = item.variant_of
			self.item_group = item.item_group
			self.uom = self.uom or item.stock_uom
		self.item_image = item_images.image_of(self.item_code)

	def set_title(self):
		if self.plan_title:
			return
		parts = [self.reference_name, self.item_name or self.item_code or self.item_group, self.party]
		self.plan_title = " · ".join(p for p in parts if p) or self.tna_template

	def check_duplicate(self):
		filters = {
			"reference_doctype": self.reference_doctype,
			"reference_name": self.reference_name,
			"status": ["!=", "Cancelled"],
			"name": ["!=", self.name],
		}
		key = (
			"reference_row"
			if self.reference_row
			else "item_code"
			if self.item_code
			else "item_group"
			if self.item_group
			else None
		)
		if key:
			filters[key] = self.get(key)
		else:
			filters["reference_row"] = ["is", "not set"]
			filters["item_code"] = ["is", "not set"]
		existing = frappe.db.get_value("TNA Plan", filters, "name")
		if existing:
			frappe.throw(
				_("TNA Plan {0} already covers this {1} line.").format(existing, _(self.reference_doctype)),
				title=_("Duplicate Plan"),
			)

	def on_update(self):
		prev = self.get_doc_before_save()
		if not prev or self.status == "Draft":
			if prev and (
				prev.target_date != self.target_date
				or prev.start_date != self.start_date
				or prev.scheduling_direction != self.scheduling_direction
				or prev.qty != self.qty
			):
				frappe.flags.tna_reschedule_draft = self.name
			return
		fields = ("plan_owner", "target_date", "party", "item_code", "item_image", "company")
		changed = [f for f in fields if prev.get(f) != self.get(f)]
		if changed:
			for f in fields:
				frappe.db.set_value(
					"TNA Plan Activity", {"tna_plan": self.name}, f, self.get(f), update_modified=False
				)

	def on_change(self):
		if frappe.flags.get("tna_reschedule_draft") == self.name:
			frappe.flags.tna_reschedule_draft = None
			plan_service.reschedule(self.name)

	def on_trash(self):
		if self.status not in ("Draft", "Cancelled") and not is_manager():
			frappe.throw(_("Only Draft or Cancelled plans can be deleted."))
		frappe.flags.in_plan_delete = True
		try:
			for name in frappe.get_all("TNA Plan Activity", filters={"tna_plan": self.name}, pluck="name"):
				frappe.delete_doc("TNA Plan Activity", name, ignore_permissions=True, force=True)
			for dt in ("TNA Activity Log", "TNA Plan Revision"):
				frappe.db.delete(dt, {"tna_plan": self.name})
		finally:
			frappe.flags.in_plan_delete = False


# ---------------------------------------------------------------- whitelisted actions
def _plan(name, ptype="write"):
	doc = frappe.get_doc("TNA Plan", name)
	doc.check_permission(ptype)
	return doc


@frappe.whitelist()
def get_schedule(name):
	"""Activities and display settings for the plan form's schedule view and Gantt."""
	_plan(name, "read")
	settings = get_settings()
	acts = frappe.get_all(
		"TNA Plan Activity",
		filters={"tna_plan": name},
		fields=[
			"name",
			"sequence",
			"activity",
			"activity_group",
			"status",
			"health",
			"owner_user",
			"duration",
			"predecessors",
			"offset_days",
			"planned_start",
			"planned_end",
			"baseline_start",
			"baseline_end",
			"actual_start",
			"actual_end",
			"forecast_start",
			"forecast_end",
			"delay_days",
			"progress",
			"is_critical_path",
			"is_milestone",
			"completion_mode",
			"delay_reason",
		],
		order_by="sequence asc",
	)
	return {
		"activities": acts,
		"colors": {
			"On Track": settings.color_on_track,
			"At Risk": settings.color_at_risk,
			"Delayed": settings.color_delayed,
			"Completed On Time": settings.color_on_track,
			"Completed Late": settings.color_at_risk,
			"": settings.color_pending,
		},
		"can_plan": is_planner(),
	}


@frappe.whitelist()
def activate(name):
	_plan(name)
	plan_service.activate_plan(name)


@frappe.whitelist()
def replan(name, reason=None, use_forecast=0):
	_plan(name)
	plan_service.reschedule(
		name,
		reason=reason,
		revision_type="Forecast Applied" if int(use_forecast) else "Re-plan",
		use_forecast=bool(int(use_forecast)),
	)


@frappe.whitelist()
def change_template(name, tna_template, reason=None):
	_plan(name)
	plan_service.change_template(name, tna_template, reason)


@frappe.whitelist()
def update_activities(name, rows, reason=None):
	_plan(name)
	plan_service.update_activities(name, frappe.parse_json(rows), reason)


@frappe.whitelist()
def set_target_date(name, target_date, reason=None):
	_plan(name)
	plan_service.set_target_date(name, target_date, reason, mode="Auto Re-plan")


@frappe.whitelist()
def set_status(name, action, reason=None):
	_plan(name)
	if action not in ("hold", "resume", "cancel"):
		frappe.throw(_("Unknown action {0}").format(action))
	plan_service.set_plan_status(name, action, reason)


@frappe.whitelist()
def refresh(name):
	_plan(name, "read")
	plan_service.refresh_plan(name)
