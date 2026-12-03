# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt
"""Plans created from a source document (Sales Order by default, any doctype
configured under *Plan Sources* in TNA Settings)."""

import frappe
from frappe import _
from frappe.utils import flt, getdate

from tna_management import plan_service
from tna_management.rules import RuleContext, default_template, match_template
from tna_management.utils import get_settings, is_enabled


def reference_config(doctype):
	if not is_enabled():
		return None
	for row in get_settings().reference_doctypes:
		if row.enabled and row.reference_doctype == doctype:
			return row
	return None


def _target_for(doc, row, cfg):
	field = cfg.target_date_field
	if not field:
		return None
	for src in filter(None, (row, doc)):
		if src.get(field):
			return getdate(src.get(field))
	return None


def _lines(doc, cfg):
	"""Raw lines of the source document, including packed items when configured."""
	if cfg.granularity == "Document":
		return [None]
	rows = list(doc.get(cfg.items_field or "items") or [])
	if cfg.include_packed_items and doc.get("packed_items"):
		bundles = {p.parent_detail_docname for p in doc.packed_items}
		rows = [r for r in rows if r.name not in bundles] + list(doc.packed_items)
	return rows


def group_lines(doc, cfg):
	"""Plan candidates for a source document according to the configured granularity."""
	groups = {}
	item_field = cfg.item_field or "item_code"
	for row in _lines(doc, cfg):
		if row is None:
			key = (doc.doctype, doc.name)
			groups[key] = {
				"key": doc.name,
				"reference_row": None,
				"item_code": None,
				"qty": None,
				"row": None,
			}
			continue
		item_code = row.get(item_field) or row.get("item_code")
		item = (
			frappe.get_cached_value(
				"Item", item_code, ["item_name", "variant_of", "item_group", "stock_uom"], as_dict=True
			)
			if item_code
			else frappe._dict()
		)
		qty = flt(row.get(cfg.qty_field or "qty"))
		target = _target_for(doc, row, cfg)
		if cfg.granularity == "Item Template":
			gkey = item.variant_of or item_code
			base = {"item_code": gkey, "reference_row": None}
		elif cfg.granularity == "Item Group":
			gkey = item.item_group
			base = {"item_code": None, "item_group": item.item_group, "reference_row": None}
		else:
			gkey = row.name
			base = {"item_code": item_code, "reference_row": row.name}
		g = groups.get(gkey)
		if not g:
			g = groups[gkey] = {
				"key": gkey,
				**base,
				"item_name": frappe.get_cached_value("Item", base["item_code"], "item_name")
				if base.get("item_code")
				else (base.get("item_group") or ""),
				"qty": 0,
				"uom": row.get(cfg.uom_field or "uom") or item.stock_uom,
				"target_date": target,
				"row": row,
				"is_packed_item": row.doctype == "Packed Item",
			}
		g["qty"] += qty
		if target and (not g.get("target_date") or target < g["target_date"]):
			g["target_date"] = target
	return list(groups.values())


def _values(doc, cfg, group):
	party = doc.get(cfg.party_field) if cfg.party_field else None
	return {
		"company": doc.get("company"),
		"reference_doctype": doc.doctype,
		"reference_name": doc.name,
		"reference_row": group.get("reference_row"),
		"item_code": group.get("item_code"),
		"item_group": group.get("item_group"),
		"qty": group.get("qty"),
		"uom": group.get("uom"),
		"party_type": cfg.party_type if party else None,
		"party": party,
		"party_reference": doc.get(cfg.party_reference_field) if cfg.party_reference_field else None,
		"order_date": doc.get(cfg.start_date_field) if cfg.start_date_field else None,
		"start_date": doc.get(cfg.start_date_field) if cfg.start_date_field else None,
		"target_date": group.get("target_date")
		or (doc.get(cfg.target_date_field) if cfg.target_date_field else None),
		"department": doc.get("department"),
	}


def _existing_plan(doc, group):
	filters = {"reference_doctype": doc.doctype, "reference_name": doc.name, "status": ["!=", "Cancelled"]}
	if group.get("reference_row"):
		filters["reference_row"] = group["reference_row"]
	elif group.get("item_code"):
		filters["item_code"] = group["item_code"]
	elif group.get("item_group"):
		filters["item_group"] = group["item_group"]
	return frappe.db.get_value("TNA Plan", filters, ["name", "tna_template", "status"], as_dict=True)


@frappe.whitelist()
def get_plan_lines(reference_doctype, reference_name):
	"""Lines for the Create TNA Plans dialog, with suggested templates and existing plans."""
	cfg = reference_config(reference_doctype)
	if not cfg:
		frappe.throw(_("{0} is not set up as a plan source in TNA Settings.").format(_(reference_doctype)))
	doc = frappe.get_doc(reference_doctype, reference_name)
	doc.check_permission("read")
	out = []
	for g in group_lines(doc, cfg):
		values = _values(doc, cfg, g)
		existing = _existing_plan(doc, g)
		suggested = None
		if not existing:
			ctx = RuleContext(values, doc, g.get("row"))
			suggested = match_template(ctx, reference_doctype, values["company"]) or default_template(
				reference_doctype, values["company"]
			)
		out.append(
			{
				"key": g["key"],
				"reference_row": g.get("reference_row"),
				"item_code": g.get("item_code"),
				"item_group": g.get("item_group"),
				"item_name": g.get("item_name"),
				"is_packed_item": g.get("is_packed_item"),
				"qty": g.get("qty"),
				"uom": g.get("uom"),
				"target_date": values["target_date"],
				"existing_plan": existing.name if existing else None,
				"existing_status": existing.status if existing else None,
				"tna_template": existing.tna_template if existing else suggested,
			}
		)
	return {"lines": out, "granularity": cfg.granularity}


@frappe.whitelist()
def create_plans(reference_doctype, reference_name, lines, activate=0):
	"""Create one plan per selected line. lines: [{key, tna_template}]."""
	frappe.has_permission("TNA Plan", "create", throw=True)
	lines = frappe.parse_json(lines)
	return _create(
		reference_doctype,
		reference_name,
		{str(l["key"]): l.get("tna_template") for l in lines if l.get("tna_template")},
		int(activate),
	)


def _create(reference_doctype, reference_name, templates_by_key, activate, ignore_permissions=False):
	cfg = reference_config(reference_doctype)
	doc = frappe.get_doc(reference_doctype, reference_name)
	if doc.docstatus == 2:
		frappe.throw(_("{0} {1} is cancelled.").format(_(reference_doctype), reference_name))
	created, skipped = [], []
	for g in group_lines(doc, cfg):
		key = str(g["key"])
		if templates_by_key is not None and key not in templates_by_key:
			continue
		existing = _existing_plan(doc, g)
		if existing:
			skipped.append(existing.name)
			continue
		values = _values(doc, cfg, g)
		values["tna_template"] = (templates_by_key or {}).get(key) or cfg.default_template
		plan = plan_service.create_plan(
			values, doc, g.get("row"), activate=activate, ignore_permissions=ignore_permissions
		)
		created.append(plan.name)
	return {"created": created, "skipped": skipped}


@frappe.whitelist()
def get_plans(reference_doctype, reference_name):
	return frappe.get_list(
		"TNA Plan",
		filters={"reference_doctype": reference_doctype, "reference_name": reference_name},
		fields=[
			"name",
			"plan_title",
			"status",
			"health",
			"item_code",
			"tna_template",
			"target_date",
			"projected_end_date",
			"progress",
		],
		order_by="creation asc",
	)


@frappe.whitelist()
def cancel_plans(reference_doctype, reference_name, reason=None):
	doc = frappe.get_doc(reference_doctype, reference_name)
	doc.check_permission("cancel" if doc.docstatus == 1 else "write")
	names = _open_plans(reference_doctype, reference_name)
	for name in names:
		plan_service.cancel_plan(
			name, reason or _("{0} {1} is being cancelled").format(_(reference_doctype), reference_name)
		)
	return len(names)


def _open_plans(reference_doctype, reference_name):
	return frappe.get_all(
		"TNA Plan",
		filters={
			"reference_doctype": reference_doctype,
			"reference_name": reference_name,
			"status": ["not in", ("Cancelled", "Completed")],
		},
		pluck="name",
	)


# --------------------------------------------------------------------------- events
def on_document_event(doc, method):
	cfg = reference_config(doc.doctype)
	if not cfg:
		return
	if method == "on_submit" and cfg.create_mode == "Auto On Submit":
		_auto_create(doc)
	elif method == "before_cancel" and cfg.on_cancel == "Block":
		names = _open_plans(doc.doctype, doc.name)
		if names:
			links = "".join(f"<li>{frappe.utils.get_link_to_form('TNA Plan', n)}</li>" for n in names)
			frappe.throw(
				_("Cancel these TNA Plans first (use <b>TNA › Cancel Plans</b>):<ul>{0}</ul>").format(links),
				title=_("Open TNA Plans"),
			)
	elif method == "on_cancel" and cfg.on_cancel == "Cancel Plans":
		for name in _open_plans(doc.doctype, doc.name):
			plan_service.cancel_plan(name, _("{0} {1} was cancelled").format(_(doc.doctype), doc.name))
	elif method == "on_update_after_submit":
		_sync_changes(doc, cfg)


def _auto_create(doc):
	try:
		result = _create(doc.doctype, doc.name, None, activate=1, ignore_permissions=True)
		if result["created"]:
			frappe.msgprint(
				_("{0} TNA Plan(s) created.").format(len(result["created"])), alert=True, indicator="green"
			)
	except Exception:
		frappe.log_error(
			title=_("TNA Management: could not create plans for {0} {1}").format(doc.doctype, doc.name)
		)
		frappe.msgprint(
			_("TNA Plans could not be created automatically. Create them from TNA › Create Plans."),
			indicator="orange",
		)


def _sync_changes(doc, cfg):
	"""Apply target date and quantity changes on a submitted source document."""
	if cfg.on_target_date_change == "Ignore" and cfg.on_qty_change == "Ignore":
		return
	plans = frappe.get_all(
		"TNA Plan",
		filters={
			"reference_doctype": doc.doctype,
			"reference_name": doc.name,
			"status": ["not in", ("Cancelled", "Completed")],
		},
		fields=["name", "reference_row", "item_code", "item_group", "target_date", "qty"],
	)
	if not plans:
		return
	groups = group_lines(doc, cfg)
	for p in plans:
		g = next(
			(
				g
				for g in groups
				if (p.reference_row and g.get("reference_row") == p.reference_row)
				or (not p.reference_row and p.item_code and g.get("item_code") == p.item_code)
				or (not p.reference_row and not p.item_code and g.get("item_group") == p.item_group)
				or (g["reference_row"] is None and g.get("item_code") is None and g.get("item_group") is None)
			),
			None,
		)
		if not g:
			continue
		target = g.get("target_date") or (doc.get(cfg.target_date_field) if cfg.target_date_field else None)
		if (
			cfg.on_target_date_change != "Ignore"
			and target
			and getdate(target) != getdate(p.target_date or "1900-01-01")
		):
			plan_service.set_target_date(p.name, target, mode=cfg.on_target_date_change)
		if cfg.on_qty_change != "Ignore" and g.get("qty") and flt(g["qty"]) != flt(p.qty):
			plan_service.set_qty(p.name, g["qty"], replan=cfg.on_qty_change == "Update And Re-plan")
