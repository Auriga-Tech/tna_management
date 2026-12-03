# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import date_diff, getdate, today


def execute(filters=None):
	filters = frappe._dict(filters or {})
	conditions = {
		"status": ["in", ("Planned", "In Progress", "On Hold")],
		"health": ["in", ("At Risk", "Delayed")],
	}
	for f in ("company", "party", "plan_owner"):
		if filters.get(f):
			conditions[f] = filters.get(f)
	plans = frappe.get_list(
		"TNA Plan",
		filters=conditions,
		fields=[
			"name",
			"plan_title",
			"reference_doctype",
			"reference_name",
			"party",
			"item_code",
			"item_image",
			"plan_owner",
			"target_date",
			"projected_end_date",
			"health",
			"progress",
			"delayed_count",
		],
		order_by="target_date asc",
		limit_page_length=0,
	)
	today_ = getdate(today())
	for p in plans:
		p.slip_days = (
			date_diff(p.projected_end_date, p.target_date) if p.projected_end_date and p.target_date else 0
		)
		p.days_left = date_diff(p.target_date, today_) if p.target_date else None
		late = frappe.get_all(
			"TNA Plan Activity",
			filters={
				"tna_plan": p.name,
				"health": "Delayed",
				"status": ["not in", ("Completed", "Skipped", "Cancelled")],
			},
			fields=["activity"],
			order_by="planned_end asc",
			limit=3,
			pluck="activity",
		)
		p.late_activities = ", ".join(late)
	plans.sort(key=lambda p: (-(p.slip_days or 0), p.target_date or today_))
	columns = [
		{"fieldname": "name", "label": _("Plan"), "fieldtype": "Link", "options": "TNA Plan", "width": 140},
		{"fieldname": "plan_title", "label": _("Title"), "fieldtype": "Data", "width": 200},
		{"fieldname": "party", "label": _("Party"), "fieldtype": "Data", "width": 140},
		{"fieldname": "item_code", "label": _("Item"), "fieldtype": "Link", "options": "Item", "width": 190},
		{
			"fieldname": "plan_owner",
			"label": _("Plan Owner"),
			"fieldtype": "Link",
			"options": "User",
			"width": 150,
		},
		{"fieldname": "health", "label": _("Health"), "fieldtype": "Data", "width": 90},
		{"fieldname": "target_date", "label": _("Target"), "fieldtype": "Date", "width": 100},
		{"fieldname": "projected_end_date", "label": _("Projected"), "fieldtype": "Date", "width": 100},
		{"fieldname": "slip_days", "label": _("Slip (Days)"), "fieldtype": "Int", "width": 90},
		{"fieldname": "days_left", "label": _("Days Left"), "fieldtype": "Int", "width": 90},
		{"fieldname": "progress", "label": _("Progress %"), "fieldtype": "Percent", "width": 90},
		{"fieldname": "late_activities", "label": _("Late Activities"), "fieldtype": "Data", "width": 260},
	]
	summary = [
		{
			"value": len([p for p in plans if p.health == "Delayed"]),
			"label": _("Delayed"),
			"indicator": "red",
			"datatype": "Int",
		},
		{
			"value": len([p for p in plans if p.health == "At Risk"]),
			"label": _("At Risk"),
			"indicator": "orange",
			"datatype": "Int",
		},
	]
	return columns, plans, None, None, summary
