# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt
"""The classic T&A matrix: one row per plan, one column per activity, each cell
the activity's date coloured by health."""

import frappe
from frappe import _
from frappe.utils import cint


def execute(filters=None):
	filters = frappe._dict(filters or {})
	plans = get_plans(filters)
	if not plans:
		return base_columns(), []
	acts = frappe.get_all(
		"TNA Plan Activity",
		filters={"tna_plan": ["in", [p.name for p in plans]], "status": ["!=", "Cancelled"]},
		fields=[
			"tna_plan",
			"activity",
			"activity_group",
			"sequence",
			"status",
			"health",
			"planned_end",
			"actual_end",
			"forecast_end",
		],
	)
	columns = base_columns() + activity_columns(acts)
	by_plan = {}
	for a in acts:
		by_plan.setdefault(a.tna_plan, {})[a.activity] = a
	data = []
	for p in plans:
		row = dict(p)
		for a in by_plan.get(p.name, {}).values():
			key = fieldname(a.activity)
			if a.status == "Completed":
				row[key] = a.actual_end
			elif a.status == "Skipped":
				row[key] = None
			else:
				row[key] = a.forecast_end or a.planned_end
			row[f"{key}_h"] = a.health or ""
			row[f"{key}_s"] = a.status
			row[f"{key}_p"] = a.planned_end
		data.append(row)
	return columns, data


def fieldname(activity):
	return "a_" + frappe.scrub(activity)[:60]


def get_plans(filters):
	conditions = [
		[
			"status",
			"in",
			("Planned", "In Progress", "On Hold", "Completed")
			if filters.include_closed
			else ("Planned", "In Progress", "On Hold"),
		]
	]
	for f in ("company", "party", "reference_name", "tna_template", "health", "plan_owner"):
		if filters.get(f):
			conditions.append([f, "=", filters.get(f)])
	if filters.from_date:
		conditions.append(["target_date", ">=", filters.from_date])
	if filters.to_date:
		conditions.append(["target_date", "<=", filters.to_date])
	return frappe.get_list(
		"TNA Plan",
		filters=conditions,
		fields=[
			"name",
			"plan_title",
			"reference_name",
			"party",
			"item_code",
			"item_image",
			"qty",
			"target_date",
			"projected_end_date",
			"health",
			"progress",
		],
		order_by="target_date asc",
		limit_page_length=500,
	)


def base_columns():
	return [
		{"fieldname": "name", "label": _("Plan"), "fieldtype": "Link", "options": "TNA Plan", "width": 140},
		{"fieldname": "reference_name", "label": _("Reference"), "fieldtype": "Data", "width": 130},
		{"fieldname": "party", "label": _("Party"), "fieldtype": "Data", "width": 130},
		{"fieldname": "item_code", "label": _("Item"), "fieldtype": "Link", "options": "Item", "width": 130},
		{"fieldname": "qty", "label": _("Qty"), "fieldtype": "Float", "width": 80},
		{"fieldname": "target_date", "label": _("Target"), "fieldtype": "Date", "width": 100},
		{"fieldname": "projected_end_date", "label": _("Projected"), "fieldtype": "Date", "width": 100},
		{"fieldname": "health", "label": _("Health"), "fieldtype": "Data", "width": 100},
		{"fieldname": "progress", "label": _("Progress %"), "fieldtype": "Percent", "width": 90},
	]


def activity_columns(acts):
	groups = {
		g.name: cint(g.sequence) for g in frappe.get_all("TNA Activity Group", fields=["name", "sequence"])
	}
	order = {}
	for a in acts:
		key = (a.sequence or 999, groups.get(a.activity_group, 999))
		order[a.activity] = min(order.get(a.activity, key), key)
	return [
		{"fieldname": fieldname(name), "label": name, "fieldtype": "Date", "width": 92, "tna_activity": 1}
		for name in sorted(order, key=lambda n: order[n])
	]
