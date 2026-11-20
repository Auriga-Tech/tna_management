# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt, getdate, today


def execute(filters=None):
	filters = frappe._dict(filters or {})
	conditions = [
		["status", "not in", ("Skipped", "Cancelled")],
		["plan_status", "!=", "Draft"],
		["owner_user", "is", "set"],
	]
	if filters.company:
		conditions.append(["company", "=", filters.company])
	if filters.from_date:
		conditions.append(["planned_end", ">=", filters.from_date])
	if filters.to_date:
		conditions.append(["planned_end", "<=", filters.to_date])
	rows = frappe.get_list(
		"TNA Plan Activity",
		filters=conditions,
		fields=["owner_user", "status", "health", "delay_days", "planned_end"],
		limit_page_length=0,
	)
	today_ = getdate(today())
	stats = {}
	for r in rows:
		s = stats.setdefault(
			r.owner_user,
			dict(
				owner=r.owner_user, assigned=0, completed=0, on_time=0, late=0, open=0, overdue=0, delay=0.0
			),
		)
		s["assigned"] += 1
		if r.status == "Completed":
			s["completed"] += 1
			if r.health == "Completed Late":
				s["late"] += 1
				s["delay"] += flt(r.delay_days)
			else:
				s["on_time"] += 1
		else:
			s["open"] += 1
			if r.planned_end and getdate(r.planned_end) < today_:
				s["overdue"] += 1
	data = []
	for s in stats.values():
		s["on_time_pct"] = s["on_time"] / s["completed"] * 100 if s["completed"] else 0
		s["avg_delay"] = s["delay"] / s["late"] if s["late"] else 0
		s["full_name"] = frappe.utils.get_fullname(s["owner"])
		data.append(s)
	data.sort(key=lambda s: (-s["overdue"], s["on_time_pct"]))
	columns = [
		{"fieldname": "owner", "label": _("Owner"), "fieldtype": "Link", "options": "User", "width": 200},
		{"fieldname": "full_name", "label": _("Name"), "fieldtype": "Data", "width": 160},
		{"fieldname": "assigned", "label": _("Assigned"), "fieldtype": "Int", "width": 90},
		{"fieldname": "completed", "label": _("Completed"), "fieldtype": "Int", "width": 100},
		{"fieldname": "on_time_pct", "label": _("On Time %"), "fieldtype": "Percent", "width": 100},
		{"fieldname": "late", "label": _("Completed Late"), "fieldtype": "Int", "width": 120},
		{
			"fieldname": "avg_delay",
			"label": _("Avg Delay (Days)"),
			"fieldtype": "Float",
			"precision": 1,
			"width": 130,
		},
		{"fieldname": "open", "label": _("Open"), "fieldtype": "Int", "width": 80},
		{"fieldname": "overdue", "label": _("Overdue"), "fieldtype": "Int", "width": 90},
	]
	return columns, data
