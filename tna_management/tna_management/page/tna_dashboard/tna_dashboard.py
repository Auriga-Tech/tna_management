# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt
"""Data for the TNA Dashboard page.

The page receives one list of plans and one list of their activities and derives
every card, chart and table from those two lists, so a figure and its drill-down
always count the same rows. The flags set here are the single definition of
"overdue", "due soon" and "on time"; overdue and due soon match the
"Overdue Activities" and "Activities Due This Week" number cards.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, date_diff, flt, getdate, today
from frappe.utils.xlsxutils import make_xlsx

from tna_management.utils import DONE_STATES, LIVE_PLAN_STATES

SCOPES = {
	"Active": LIVE_PLAN_STATES,
	"Open (with On Hold)": ("Planned", "In Progress", "On Hold"),
	"Completed": ("Completed",),
	"All Activated": ("Planned", "In Progress", "On Hold", "Completed"),
}
DUE_SOON_DAYS = 7
PLAN_FILTERS = ("company", "party", "tna_template", "plan_owner")


@frappe.whitelist()
def get_data(filters: str | dict | None = None):
	frappe.has_permission("TNA Plan", "read", throw=True)
	filters = frappe._dict(frappe.parse_json(filters) or {})
	today_ = getdate(today())

	plans = _plans(filters)
	activities = _activities(plans, today_)
	users = {p.plan_owner for p in plans} | {a.owner_user for a in activities}
	names = {
		u.name: u.full_name
		for u in frappe.get_all(
			"User", filters={"name": ["in", [u for u in users if u]]}, fields=["name", "full_name"]
		)
	}
	groups = frappe.get_all("TNA Activity Group", pluck="name", order_by="sequence asc, name asc")
	return {
		"as_of": str(today_),
		"due_soon_days": DUE_SOON_DAYS,
		"plans": plans,
		"activities": activities,
		"user_names": names,
		"groups": groups,
	}


def _plans(filters):
	conditions = [["status", "in", SCOPES.get(filters.scope) or SCOPES["Active"]]]
	for field in PLAN_FILTERS:
		if filters.get(field):
			conditions.append([field, "=", filters.get(field)])
	if filters.from_date:
		conditions.append(["target_date", ">=", filters.from_date])
	if filters.to_date:
		conditions.append(["target_date", "<=", filters.to_date])
	plans = frappe.get_list(
		"TNA Plan",
		filters=conditions,
		fields=[
			"name",
			"plan_title",
			"status",
			"health",
			"company",
			"party",
			"item_code",
			"item_name",
			"item_image",
			"qty",
			"uom",
			"plan_owner",
			"tna_template",
			"reference_doctype",
			"reference_name",
			"target_date",
			"projected_end_date",
			"progress",
		],
		order_by="target_date asc, name asc",
		limit_page_length=0,
	)
	for p in plans:
		p.slip_days = (
			date_diff(p.projected_end_date, p.target_date) if p.projected_end_date and p.target_date else 0
		)
	return plans


def _activities(plans, today_):
	if not plans:
		return []
	by_plan = {p.name: p for p in plans}
	rows = frappe.get_list(
		"TNA Plan Activity",
		filters=[
			["tna_plan", "in", list(by_plan)],
			["status", "not in", ("Skipped", "Cancelled")],
		],
		fields=[
			"name",
			"tna_plan",
			"sequence",
			"activity",
			"activity_group",
			"status",
			"health",
			"owner_user",
			"planned_start",
			"planned_end",
			"actual_end",
			"delay_days",
			"delay_reason",
			"is_critical_path",
		],
		order_by="planned_end asc, tna_plan asc, sequence asc",
		limit_page_length=0,
	)
	soon = getdate(add_days(today_, DUE_SOON_DAYS))
	for a in rows:
		plan = by_plan[a.tna_plan]
		classify(a, plan.status, today_, soon)
		a.party = plan.party
		a.item_name = plan.item_name or plan.item_code
		a.item_image = plan.item_image
	return rows


def classify(a, plan_status, today_, soon):
	"""Set done / overdue / due_soon / on_time / bucket on one activity row."""
	end = getdate(a.planned_end) if a.planned_end else None
	a.done = a.status in DONE_STATES
	live = plan_status in LIVE_PLAN_STATES and not a.done and end is not None
	a.overdue = bool(live and end < today_)
	a.due_soon = bool(live and today_ <= end <= soon)
	a.on_time = None
	if a.status == "Completed" and end and a.actual_end:
		a.on_time = getdate(a.actual_end) <= end
	a.overdue_days = date_diff(today_, end) if a.overdue else 0
	if a.status == "Completed":
		a.bucket = "Completed"
	elif a.overdue or a.health == "Delayed":
		a.bucket = "Delayed"
	elif a.health == "At Risk":
		a.bucket = "At Risk"
	else:
		a.bucket = "On Track"
	return a


@frappe.whitelist(methods=["POST"])
def export(title: str, columns: str, rows: str):
	"""Excel file of exactly the rows the page is showing."""
	frappe.has_permission("TNA Plan", "export", throw=True)
	columns = frappe.parse_json(columns)
	rows = frappe.parse_json(rows)
	data = [[_cell(c) for c in columns]] + [[_cell(v) for v in row] for row in rows]
	name = frappe.scrub(title)[:60] or "tna_dashboard"
	frappe.response["filename"] = f"{name}.xlsx"
	frappe.response["filecontent"] = make_xlsx(data, _("TNA Dashboard")).getvalue()
	frappe.response["type"] = "binary"


def _cell(value):
	if isinstance(value, bool) or value is None:
		return "" if value is None else cint(value)
	if isinstance(value, int | float):
		return flt(value)
	text = str(value)
	# keep user text from being read as a spreadsheet formula
	return "'" + text if text[:1] in ("=", "+", "-", "@") else text
