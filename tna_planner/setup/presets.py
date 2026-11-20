# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt
"""Industry preset packs: activity groups, checklists, activities and templates
shipped as JSON and loaded on request from TNA Settings. Loading is additive:
records that already exist are left untouched."""

import json
from pathlib import Path

import frappe
from frappe import _

PRESET_DIR = Path(__file__).parent / "presets"

ACTIVITY_KEYS = {
	"group": "activity_group",
	"duration": "default_duration",
	"mode": "completion_mode",
	"linked_doctype": "linked_doctype",
	"condition": "match_condition",
	"basis": "completion_basis",
	"milestone": "is_milestone",
	"mandatory": "is_mandatory",
	"critical": "is_critical",
	"customer_visible": "customer_visible",
	"checklist": "checklist_template",
	"auto_exists": "auto_complete_if_exists",
	"approver_role": "approver_role",
	"description": "description",
	"attachment": "requires_attachment",
}


def available():
	out = []
	for path in sorted(PRESET_DIR.glob("*.json")):
		data = json.loads(path.read_text())
		out.append(
			{
				"preset": path.stem,
				"title": data["title"],
				"description": data.get("description", ""),
				"templates": [t["name"] for t in data.get("templates", [])],
				"loaded": all(frappe.db.exists("TNA Template", t["name"]) for t in data.get("templates", [])),
			}
		)
	return out


def load(preset):
	path = PRESET_DIR / f"{preset}.json"
	if not path.exists() or path.parent != PRESET_DIR:
		frappe.throw(_("Unknown preset {0}").format(preset))
	data = json.loads(path.read_text())
	created = {"activities": 0, "templates": 0}

	for name, seq in data.get("activity_groups", []):
		if not frappe.db.exists("TNA Activity Group", name):
			frappe.get_doc(
				{"doctype": "TNA Activity Group", "activity_group_name": name, "sequence": seq}
			).insert(ignore_permissions=True)

	for cl in data.get("checklists", []):
		if not frappe.db.exists("TNA Checklist Template", cl["name"]):
			frappe.get_doc(
				{
					"doctype": "TNA Checklist Template",
					"template_name": cl["name"],
					"items": [{"check_item": i, "mandatory": 1} for i in cl["items"]],
				}
			).insert(ignore_permissions=True)

	category = data.get("category")
	if category and not frappe.db.exists("TNA Template Category", category):
		frappe.get_doc({"doctype": "TNA Template Category", "category_name": category}).insert(
			ignore_permissions=True
		)

	for act in data.get("activities", []):
		if frappe.db.exists("TNA Activity", act["name"]):
			continue
		doc = {"doctype": "TNA Activity", "activity_name": act["name"]}
		for key, field in ACTIVITY_KEYS.items():
			if key in act:
				doc[field] = act[key]
		if doc.get("approver_role") and not frappe.db.exists("Role", doc["approver_role"]):
			doc.pop("approver_role")
		if doc.get("linked_doctype") and not frappe.db.exists("DocType", doc["linked_doctype"]):
			doc["completion_mode"] = "Manual"
			doc.pop("linked_doctype")
		frappe.get_doc(doc).insert(ignore_permissions=True)
		created["activities"] += 1

	for tpl in data.get("templates", []):
		if frappe.db.exists("TNA Template", tpl["name"]):
			continue
		rows = []
		for r in tpl["activities"]:
			seq, activity, duration, preds, offset = (list(r) + [None] * 5)[:5]
			row = {
				"sequence": seq,
				"activity": activity,
				"duration": duration,
				"predecessors": preds or "",
				"offset_days": offset or 0,
			}
			extra = tpl.get("per_qty", {}).get(str(seq))
			if extra:
				row.update(
					duration_basis="Per Quantity",
					qty_per_day=extra[0],
					min_duration=extra[1],
					max_duration=extra[2],
				)
			rows.append(row)
		frappe.get_doc(
			{
				"doctype": "TNA Template",
				"template_name": tpl["name"],
				"template_category": category,
				"scheduling_direction": tpl.get("direction", ""),
				"buffer_days": tpl.get("buffer", 0),
				"remarks": tpl.get("description", ""),
				"activities": rows,
			}
		).insert(ignore_permissions=True)
		created["templates"] += 1
	return created
