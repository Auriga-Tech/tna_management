# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt
"""ToDo assignments for plan activities, either all at activation or just in
time when an activity's predecessors are finished."""

import frappe
from frappe import _
from frappe.desk.form import assign_to
from frappe.utils import cint

from tna_management.scheduling.engine import SchedulingError, parse_predecessors
from tna_management.utils import DONE_STATES, LIVE_PLAN_STATES, get_settings

DOCTYPE = "TNA Plan Activity"


def assign(doc):
	settings = get_settings()
	if not settings.create_assignments or not doc.owner_user or doc.status in DONE_STATES:
		return
	plan_title = frappe.db.get_value("TNA Plan", doc.tna_plan, "plan_title") or doc.tna_plan
	assign_to._add(
		{
			"assign_to": [doc.owner_user],
			"doctype": DOCTYPE,
			"name": doc.name,
			"description": _("{0} for {1}").format(doc.activity, plan_title),
			"date": doc.planned_end,
			"priority": "High" if doc.is_critical_path else "Medium",
		},
		ignore_permissions=True,
	)
	doc.db_set("assigned", 1, update_modified=False)


def unassign(doc):
	if not frappe.db.exists(
		"ToDo", {"reference_type": DOCTYPE, "reference_name": doc.name, "status": "Open"}
	):
		return
	assign_to.close_all_assignments(DOCTYPE, doc.name, ignore_permissions=True)
	doc.db_set("assigned", 0, update_modified=False)


def reassign(doc, old_owner):
	if old_owner:
		todos = frappe.get_all(
			"ToDo",
			filters={
				"reference_type": DOCTYPE,
				"reference_name": doc.name,
				"allocated_to": old_owner,
				"status": "Open",
			},
			pluck="name",
		)
		for todo in todos:
			frappe.db.set_value("ToDo", todo, "status", "Cancelled")
	doc.db_set("assigned", 0, update_modified=False)
	if is_ready(doc):
		assign(doc)


def is_ready(doc, statuses=None):
	"""True when the activity can be worked on: plan live and predecessors finished
	(or the setting assigns everything at activation)."""
	plan_status = frappe.db.get_value("TNA Plan", doc.tna_plan, "status")
	if plan_status not in LIVE_PLAN_STATES:
		return False
	if get_settings().assignment_timing == "At Activation":
		return True
	try:
		links = parse_predecessors(doc.predecessors)
	except SchedulingError:
		return True
	if not links:
		return True
	if statuses is None:
		statuses = dict(
			frappe.get_all(
				"TNA Plan Activity",
				filters={"tna_plan": doc.tna_plan},
				fields=["sequence", "status"],
				as_list=True,
			)
		)
	return all(statuses.get(link.seq) in DONE_STATES or statuses.get(link.seq) is None for link in links)


def assign_ready(plan_name):
	if not get_settings().create_assignments:
		return
	acts = frappe.get_all(
		"TNA Plan Activity",
		filters={"tna_plan": plan_name},
		fields=["name", "sequence", "status", "assigned", "owner_user"],
	)
	statuses = {cint(a.sequence): a.status for a in acts}
	for a in acts:
		if a.assigned or not a.owner_user or a.status in DONE_STATES:
			continue
		doc = frappe.get_doc("TNA Plan Activity", a.name)
		if is_ready(doc, statuses):
			assign(doc)
