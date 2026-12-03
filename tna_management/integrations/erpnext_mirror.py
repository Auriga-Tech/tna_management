# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt
"""Optional one-way mirror of a TNA plan into ERPNext Project / Task, for teams
that already follow work in the Projects module. TNA Plan Activity stays the
source of truth; Task status follows it."""

import frappe
from frappe import _

from tna_management.utils import get_settings

TASK_STATUS = {
	"Not Started": "Open",
	"In Progress": "Working",
	"Pending Approval": "Pending Review",
	"Rejected": "Working",
	"On Hold": "Open",
	"Completed": "Completed",
	"Skipped": "Cancelled",
	"Cancelled": "Cancelled",
}


def _mode():
	return get_settings().mirror_to_erpnext or "None"


def on_activate(plan_name):
	mode = _mode()
	if mode == "None":
		return
	plan = frappe.get_doc("TNA Plan", plan_name)
	try:
		if mode == "Project And Tasks" and not plan.project:
			project = frappe.get_doc(
				{
					"doctype": "Project",
					"project_name": f"{plan.plan_title or plan.name} ({plan.name})"[:140],
					"company": plan.company,
					"expected_start_date": plan.start_date,
					"expected_end_date": plan.target_date or plan.planned_end_date,
					"customer": plan.party if plan.party_type == "Customer" else None,
					"notes": _("Created from TNA Plan {0}").format(plan.name),
				}
			).insert(ignore_permissions=True)
			plan.db_set("project", project.name)
		for name in frappe.get_all(
			"TNA Plan Activity", filters={"tna_plan": plan_name, "task": ["is", "not set"]}, pluck="name"
		):
			_create_task(frappe.get_doc("TNA Plan Activity", name), plan)
	except Exception:
		frappe.log_error(title=_("TNA Management: could not mirror plan {0} to ERPNext").format(plan_name))


def _create_task(act, plan):
	task = frappe.get_doc(
		{
			"doctype": "Task",
			"subject": f"{act.activity} · {plan.plan_title or plan.name}"[:140],
			"project": plan.project,
			"exp_start_date": act.planned_start,
			"exp_end_date": act.planned_end,
			"status": TASK_STATUS.get(act.status, "Open"),
			"is_milestone": act.is_milestone,
			"description": _("TNA Plan {0}, activity {1}").format(plan.name, act.name),
		}
	)
	task.flags.ignore_permissions = True
	task.insert()
	act.db_set("task", task.name, update_modified=False)


def sync_activity(act):
	if _mode() == "None" or not act.task:
		return
	try:
		values = {
			"status": TASK_STATUS.get(act.status, "Open"),
			"exp_start_date": act.planned_start,
			"exp_end_date": act.planned_end,
			"act_start_date": act.actual_start,
			"act_end_date": act.actual_end,
		}
		if act.status == "Completed":
			values["completed_on"] = act.actual_end
		frappe.db.set_value("Task", act.task, values)
	except Exception:
		frappe.log_error(title=_("TNA Management: could not update Task {0}").format(act.task))


def on_cancel(plan_name):
	if _mode() == "None":
		return
	for task in frappe.get_all(
		"TNA Plan Activity", filters={"tna_plan": plan_name, "task": ["is", "set"]}, pluck="task"
	):
		if frappe.db.get_value("Task", task, "status") != "Completed":
			frappe.db.set_value("Task", task, "status", "Cancelled")
