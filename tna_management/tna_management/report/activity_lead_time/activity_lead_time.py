# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt
"""Planned vs actual duration per activity, to tune templates from history."""

import frappe
from frappe import _
from frappe.utils import date_diff, flt


def execute(filters=None):
	filters = frappe._dict(filters or {})
	conditions = [["status", "=", "Completed"], ["actual_start", "is", "set"], ["actual_end", "is", "set"]]
	if filters.company:
		conditions.append(["company", "=", filters.company])
	if filters.from_date:
		conditions.append(["actual_end", ">=", filters.from_date])
	if filters.to_date:
		conditions.append(["actual_end", "<=", filters.to_date])
	if filters.activity_group:
		conditions.append(["activity_group", "=", filters.activity_group])
	if filters.tna_template:
		plans = frappe.get_all("TNA Plan", filters={"tna_template": filters.tna_template}, pluck="name")
		conditions.append(["tna_plan", "in", plans or [""]])
	rows = frappe.get_list(
		"TNA Plan Activity",
		filters=conditions,
		fields=[
			"activity",
			"activity_group",
			"duration",
			"baseline_start",
			"baseline_end",
			"actual_start",
			"actual_end",
		],
		limit_page_length=0,
	)
	stats = {}
	for r in rows:
		planned = (
			date_diff(r.baseline_end, r.baseline_start) + 1
			if r.baseline_start and r.baseline_end
			else flt(r.duration)
		)
		actual = date_diff(r.actual_end, r.actual_start) + 1
		s = stats.setdefault(
			r.activity,
			{
				"activity": r.activity,
				"activity_group": r.activity_group,
				"count": 0,
				"planned": 0.0,
				"actual": 0.0,
				"min": None,
				"max": None,
			},
		)
		s["count"] += 1
		s["planned"] += planned
		s["actual"] += actual
		s["min"] = actual if s["min"] is None else min(s["min"], actual)
		s["max"] = actual if s["max"] is None else max(s["max"], actual)
	data = []
	for s in stats.values():
		s["avg_planned"] = s["planned"] / s["count"]
		s["avg_actual"] = s["actual"] / s["count"]
		s["variance"] = s["avg_actual"] - s["avg_planned"]
		data.append(s)
	data.sort(key=lambda s: -s["variance"])
	columns = [
		{
			"fieldname": "activity",
			"label": _("Activity"),
			"fieldtype": "Link",
			"options": "TNA Activity",
			"width": 220,
		},
		{
			"fieldname": "activity_group",
			"label": _("Group"),
			"fieldtype": "Link",
			"options": "TNA Activity Group",
			"width": 160,
		},
		{"fieldname": "count", "label": _("Completed"), "fieldtype": "Int", "width": 100},
		{
			"fieldname": "avg_planned",
			"label": _("Avg Planned Days"),
			"fieldtype": "Float",
			"precision": 1,
			"width": 130,
		},
		{
			"fieldname": "avg_actual",
			"label": _("Avg Actual Days"),
			"fieldtype": "Float",
			"precision": 1,
			"width": 130,
		},
		{
			"fieldname": "variance",
			"label": _("Variance (Days)"),
			"fieldtype": "Float",
			"precision": 1,
			"width": 130,
		},
		{"fieldname": "min", "label": _("Fastest"), "fieldtype": "Int", "width": 90},
		{"fieldname": "max", "label": _("Slowest"), "fieldtype": "Int", "width": 90},
	]
	return columns, data
