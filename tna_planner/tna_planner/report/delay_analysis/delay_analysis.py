# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import flt, getdate, today

GROUP_FIELDS = {
	"Activity": "activity",
	"Activity Group": "activity_group",
	"Owner": "owner_user",
	"Delay Reason": "delay_reason",
	"Delay Responsibility": "delay_category",
	"Party": "party",
	"Plan Owner": "plan_owner",
}


def execute(filters=None):
	filters = frappe._dict(filters or {})
	group_by = filters.group_by or "Activity"
	field = GROUP_FIELDS[group_by]
	conditions = [["status", "not in", ("Skipped", "Cancelled")], ["plan_status", "!=", "Draft"]]
	for f in ("company", "party", "owner_user", "activity_group"):
		if filters.get(f):
			conditions.append([f, "=", filters.get(f)])
	if filters.from_date:
		conditions.append(["planned_end", ">=", filters.from_date])
	conditions.append(["planned_end", "<=", filters.to_date or today()])
	rows = frappe.get_list(
		"TNA Plan Activity",
		filters=conditions,
		fields=[field + " as grp", "status", "delay_days", "planned_end"],
		limit_page_length=0,
	)
	stats = {}
	for r in rows:
		key = r.grp or _("Not set")
		s = stats.setdefault(
			key, {"group": key, "activities": 0, "late": 0, "delay_total": 0, "open_overdue": 0}
		)
		s["activities"] += 1
		if flt(r.delay_days) > 0:
			s["late"] += 1
			s["delay_total"] += flt(r.delay_days)
		if r.status != "Completed" and r.planned_end and getdate(r.planned_end) < getdate(today()):
			s["open_overdue"] += 1
	data = []
	for s in sorted(stats.values(), key=lambda x: -x["delay_total"]):
		s["late_pct"] = s["late"] / s["activities"] * 100 if s["activities"] else 0
		s["avg_delay"] = s["delay_total"] / s["late"] if s["late"] else 0
		data.append(s)
	columns = [
		{"fieldname": "group", "label": _(group_by), "fieldtype": "Data", "width": 220},
		{"fieldname": "activities", "label": _("Activities"), "fieldtype": "Int", "width": 100},
		{"fieldname": "late", "label": _("Late"), "fieldtype": "Int", "width": 80},
		{"fieldname": "late_pct", "label": _("Late %"), "fieldtype": "Percent", "width": 90},
		{
			"fieldname": "avg_delay",
			"label": _("Avg Delay (Days)"),
			"fieldtype": "Float",
			"precision": 1,
			"width": 130,
		},
		{
			"fieldname": "delay_total",
			"label": _("Total Delay (Days)"),
			"fieldtype": "Float",
			"precision": 0,
			"width": 130,
		},
		{"fieldname": "open_overdue", "label": _("Open & Overdue"), "fieldtype": "Int", "width": 120},
	]
	top = data[:15]
	chart = {
		"data": {
			"labels": [d["group"] for d in top],
			"datasets": [{"name": _("Total Delay (Days)"), "values": [d["delay_total"] for d in top]}],
		},
		"type": "bar",
		"colors": ["#d32f2f"],
	}
	return columns, data, None, chart
