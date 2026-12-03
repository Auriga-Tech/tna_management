# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt
"""Progress plan activities from ERPNext transactions.

One generic handler serves every doctype listed under *Progress From Documents*
in TNA Settings. For each document (or each of its lines) it finds the plan
activities it belongs to, records the link on the activity, and recalculates
the activity's progress and status.

Plans are found by:
  * the manual ``tna_plan`` / ``tna_plan_activity`` fields the app adds, or
  * following ERPNext's own references back to the plan's source document
    (e.g. Purchase Order Item -> sales_order / sales_order_item), or
  * open plans for the same item, when "Match Open Plans By Item" is on.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate

from tna_management.utils import DONE_STATES, OPEN_PLAN_STATES, doc_date, get_settings

# (header field, line detail field) pairs ERPNext uses to point at a source line
DETAIL_PAIRS = {
	"Sales Order": (
		("sales_order", "sales_order_item"),
		("against_sales_order", "so_detail"),
		("sales_order", "so_detail"),
	),
	"Purchase Order": (("purchase_order", "purchase_order_item"), ("purchase_order", "po_detail")),
	"Work Order": (("work_order", None),),
	"Material Request": (("material_request", "material_request_item"),),
	"Quotation": (("prevdoc_docname", None),),
}
# documents whose own references lead further back to a plan source
CHAIN_FIELDS = (
	("purchase_order", "purchase_order_item", "Purchase Order", "Purchase Order Item"),
	("purchase_order", "po_detail", "Purchase Order", "Purchase Order Item"),
	("material_request", "material_request_item", "Material Request", "Material Request Item"),
	("work_order", None, "Work Order", None),
	("delivery_note", "dn_detail", "Delivery Note", "Delivery Note Item"),
	("production_plan", "production_plan_item", "Production Plan", "Production Plan Item"),
)


def linked_config(doctype):
	"""The enabled TNA Linked DocType row for a doctype, cached per request."""
	cache = getattr(frappe.local, "tna_linked_config", None)
	if cache is None:
		cache = {}
		try:
			settings = get_settings()
			if settings.enabled:
				for row in settings.linked_doctypes:
					if row.enabled:
						cache[row.linked_doctype] = row
		except frappe.DoesNotExistError:
			pass
		frappe.local.tna_linked_config = cache
	return cache.get(doctype)


def reference_doctypes():
	return {r.reference_doctype for r in get_settings().reference_doctypes if r.enabled}


# --------------------------------------------------------------------------- events
def on_document_event(doc, method):
	cfg = linked_config(doc.doctype)
	if not cfg or doc.flags.tna_skip:
		return
	frappe.db.savepoint("tna_linking")
	try:
		if method in ("on_cancel", "on_trash"):
			if cfg.reverse_on_cancel or method == "on_trash":
				unlink_document(doc)
		elif method == "on_submit" or (method == "on_update" and doc.docstatus == 0):
			link_document(doc, cfg)
	except Exception:
		# TNA tracking must never stop the user's transaction
		frappe.db.rollback(save_point="tna_linking")
		frappe.log_error(
			title=_("TNA Management: could not update activities from {0} {1}").format(doc.doctype, doc.name)
		)
		frappe.msgprint(
			_("TNA activities could not be updated from this document. The error is in the Error Log."),
			indicator="orange",
			alert=True,
		)


# --------------------------------------------------------------------------- matching
def _get_values(doctype, name, fields):
	if not (doctype and name):
		return None
	meta = frappe.get_meta(doctype)
	fields = [f for f in fields if f and (meta.has_field(f) or f == "name")]
	if not fields:
		return None
	table = doctype
	return frappe.db.get_value(table, name, fields, as_dict=True)


def source_refs(doc, row=None, depth=0):
	"""(reference_doctype, reference_name, reference_row) tuples this document/line points at."""
	refs = set()
	ref_dts = reference_doctypes()
	for src in filter(None, (row, doc)):
		meta = frappe.get_meta(src.doctype)
		# direct Link fields to a plan source doctype
		for df in meta.get_link_fields():
			if df.options in ref_dts and src.get(df.fieldname):
				refs.add((df.options, src.get(df.fieldname), None))
		for ref_dt, pairs in DETAIL_PAIRS.items():
			if ref_dt not in ref_dts:
				continue
			for head, detail in pairs:
				if src.get(head) and (not detail or src.get(detail)):
					refs.add((ref_dt, src.get(head), src.get(detail) if detail else None))
				elif src.get(head):
					refs.add((ref_dt, src.get(head), None))
		# Quality Inspection and similar: follow reference_type/reference_name
		if src.get("reference_type") and src.get("reference_name") and depth < 2:
			try:
				target = frappe.get_doc(src.reference_type, src.reference_name)
			except frappe.DoesNotExistError:
				target = None
			if target:
				target_row = None
				if src.get("child_row_reference"):
					target_row = next(
						(
							r
							for t in target.meta.get_table_fields()
							for r in target.get(t.fieldname)
							if r.name == src.child_row_reference
						),
						None,
					)
				refs |= source_refs(target, target_row, depth + 1)
		if depth < 2:
			for head, detail, dt, child_dt in CHAIN_FIELDS:
				if not src.get(head) or src.doctype == dt:
					continue
				if detail and src.get(detail) and child_dt:
					line = _get_values(
						child_dt,
						src.get(detail),
						[
							"name",
							"parent",
							"parenttype",
							"item_code",
							"sales_order",
							"sales_order_item",
							"against_sales_order",
							"so_detail",
							"material_request",
							"material_request_item",
							"work_order",
						],
					)
					if line:
						line.doctype = child_dt
						refs |= source_refs(
							frappe._dict(
								doctype=dt,
								**(
									_get_values(
										dt,
										src.get(head),
										["name", "sales_order", "sales_order_item", "project"],
									)
									or {}
								),
							),
							line,
							depth + 1,
						)
						continue
				head_values = _get_values(
					dt,
					src.get(head),
					["name", "sales_order", "sales_order_item", "project", "production_item"],
				)
				if head_values:
					refs |= source_refs(frappe._dict(doctype=dt, **head_values), None, depth + 1)
	return refs


def _item_of(doc, row, cfg):
	field = cfg.item_field or "item_code"
	for src in filter(None, (row, doc)):
		if src.get(field):
			return src.get(field)
		for f in ("item_code", "item", "production_item"):
			if src.get(f):
				return src.get(f)
	return None


def candidate_plans(doc, row, cfg, item_code):
	settings = get_settings()
	plans = set()
	manual_activities = set()
	if settings.linking_mode != "Auto":
		for src in filter(None, (row, doc)):
			if src.get("tna_plan_activity"):
				manual_activities.add(src.get("tna_plan_activity"))
			if src.get("tna_plan"):
				plans.add(src.get("tna_plan"))
	if manual_activities or plans:
		if settings.linking_mode == "Manual" or manual_activities:
			return plans, manual_activities
	if settings.linking_mode == "Manual" or not cfg.auto_link:
		return plans, manual_activities

	variant_of = frappe.get_cached_value("Item", item_code, "variant_of") if item_code else None
	item_group = frappe.get_cached_value("Item", item_code, "item_group") if item_code else None
	for ref_dt, ref_name, ref_row in source_refs(doc, row):
		found = frappe.get_all(
			"TNA Plan",
			filters={
				"reference_doctype": ref_dt,
				"reference_name": ref_name,
				"status": ["in", OPEN_PLAN_STATES],
			},
			fields=["name", "reference_row", "item_code", "variant_of", "item_group"],
		)
		for p in found:
			if p.reference_row:
				if ref_row and p.reference_row == ref_row:
					plans.add(p.name)
				elif not ref_row and item_code and p.item_code == item_code:
					plans.add(p.name)
			elif p.item_code:
				if not item_code or p.item_code == item_code or (variant_of and p.item_code == variant_of):
					plans.add(p.name)
			elif p.variant_of or p.item_group:
				if not item_code or variant_of == p.variant_of or item_group == p.item_group:
					plans.add(p.name)
			else:
				plans.add(p.name)

	if cfg.match_by_item and item_code:
		item_filters = [["item_code", "=", item_code]]
		if variant_of:
			item_filters = [["item_code", "in", [item_code, variant_of]]]
		for name in frappe.get_all(
			"TNA Plan", filters=[["status", "in", OPEN_PLAN_STATES], *item_filters], pluck="name"
		):
			plans.add(name)
		for name in frappe.get_all(
			"TNA Plan",
			filters={"status": ["in", OPEN_PLAN_STATES], "variant_of": item_code},
			pluck="name",
		):
			plans.add(name)
	return plans, manual_activities


def condition_ok(expr, doc, row, item_code):
	if not expr:
		return True
	item = (
		frappe.get_cached_doc("Item", item_code).as_dict()
		if item_code and frappe.db.exists("Item", item_code)
		else frappe._dict()
	)
	try:
		return bool(frappe.safe_eval(expr, None, {"doc": doc, "row": row or doc, "item": frappe._dict(item)}))
	except Exception:
		frappe.log_error(title=_("TNA Management: bad Match Condition"), message=expr)
		return False


# --------------------------------------------------------------------------- link / unlink
def link_document(doc, cfg):
	rows = (doc.get(cfg.items_field or "items") or []) if cfg.item_level else [None]
	touched = {}
	for row in rows:
		item_code = _item_of(doc, row, cfg)
		plans, manual = candidate_plans(doc, row, cfg, item_code)
		activity_names = set(manual)
		if plans:
			activity_names |= set(
				frappe.get_all(
					"TNA Plan Activity",
					filters={
						"tna_plan": ["in", list(plans)],
						"linked_doctype": doc.doctype,
						"completion_mode": "Linked Document",
					},
					pluck="name",
				)
			)
		for name in activity_names:
			act = touched.get(name) or frappe.get_doc("TNA Plan Activity", name)
			if act.plan_status not in OPEN_PLAN_STATES and act.plan_status:
				continue
			if name not in manual:
				expr = frappe.get_cached_value("TNA Activity", act.activity, "match_condition")
				if not condition_ok(expr, doc, row, item_code):
					continue
			_upsert_link(act, doc, row, cfg, item_code)
			touched[name] = act
	for act in touched.values():
		recalculate(act, cfg)


def _upsert_link(act, doc, row, cfg, item_code):
	row_name = row.name if row else None
	qty = flt((row or doc).get(cfg.qty_field or "qty"))
	existing = next(
		(
			d
			for d in act.linked_documents
			if d.linked_doctype == doc.doctype
			and d.linked_name == doc.name
			and (d.row_name or None) == row_name
		),
		None,
	)
	values = {
		"linked_doctype": doc.doctype,
		"linked_name": doc.name,
		"row_name": row_name,
		"item_code": item_code,
		"qty": qty,
		"document_date": doc_date(doc, cfg.date_field),
		"docstatus_label": "Submitted" if doc.docstatus == 1 else "Draft",
	}
	if existing:
		existing.update(values)
	else:
		act.append("linked_documents", values)


def unlink_document(doc):
	names = frappe.get_all(
		"TNA Plan Activity Document",
		filters={"linked_doctype": doc.doctype, "linked_name": doc.name, "parenttype": "TNA Plan Activity"},
		pluck="parent",
		distinct=True,
	)
	cfg = linked_config(doc.doctype)
	for name in names:
		act = frappe.get_doc("TNA Plan Activity", name)
		act.linked_documents = [
			d
			for d in act.linked_documents
			if not (d.linked_doctype == doc.doctype and d.linked_name == doc.name)
		]
		recalculate(act, cfg, removed=doc)


def recalculate(act, cfg, removed=None):
	"""Set status, dates and progress of an activity from its linked documents."""
	trigger = cfg.trigger_event if cfg else "Submit"
	docs = list(act.linked_documents)
	qualifying = [
		d
		for d in docs
		if d.docstatus_label in ("Submitted", "Existing")
		or (trigger == "Save" and d.docstatus_label == "Draft")
	]
	plan_qty = flt(frappe.db.get_value("TNA Plan", act.tna_plan, "qty"))
	threshold = flt(act.qty_threshold) or flt(get_settings().default_qty_threshold) or 100

	complete, progress = False, 0
	if act.completion_basis == "Quantity" and plan_qty:
		act.completed_qty = sum(flt(d.qty) for d in qualifying)
		progress = min(act.completed_qty / plan_qty * 100, 100)
		complete = progress >= threshold
	else:
		act.completed_qty = sum(flt(d.qty) for d in qualifying)
		complete = bool(qualifying)
		progress = 100 if complete else (10 if docs else 0)

	dates = sorted(getdate(d.document_date) for d in docs if d.document_date)
	q_dates = sorted(getdate(d.document_date) for d in qualifying if d.document_date)
	old_status = act.status
	if act.status in ("Skipped", "Cancelled"):
		pass
	elif complete:
		act.status = "Completed"
		act.actual_start = (
			act.actual_start
			if act.actual_start and old_status == "Completed"
			else (dates[0] if dates else None)
		)
		act.actual_end = q_dates[-1] if q_dates else None
		if act.actual_start and act.actual_end and getdate(act.actual_start) > getdate(act.actual_end):
			act.actual_start = act.actual_end
	elif docs:
		if act.status in ("Not Started", "Completed"):
			act.status = "In Progress"
		act.actual_start = dates[0] if dates else act.actual_start
		act.actual_end = None
	elif old_status in ("In Progress", "Completed") and removed is not None:
		act.status = "Not Started"
		act.actual_start = act.actual_end = None
	act.progress = round(progress, 1)
	# a transaction must never be blocked by TNA rules meant for manual updates
	act.flags.from_linking = True
	act.flags.from_plan_action = True
	act.flags.ignore_permissions = True
	act.save()
	if removed is not None or old_status != act.status:
		from tna_management.utils import log

		log(
			act.tna_plan,
			"Document Unlinked" if removed is not None else "Document Linked",
			act,
			from_status=old_status,
			to_status=act.status,
			document_type=(removed or frappe._dict()).get("doctype")
			or (docs[-1].linked_doctype if docs else None),
			document_name=(removed or frappe._dict()).get("name") or (docs[-1].linked_name if docs else None),
		)


# --------------------------------------------------------------------------- client helpers
@frappe.whitelist()
def get_open_activities(doctype, txt, searchfield, start, page_len, filters):
	"""Link query for the tna_plan_activity field on linked documents."""
	filters = frappe._dict(filters or {})
	conditions = {
		"status": ["not in", DONE_STATES],
		"plan_status": ["in", OPEN_PLAN_STATES],
	}
	if filters.get("tna_plan"):
		conditions["tna_plan"] = filters.tna_plan
	if filters.get("linked_doctype"):
		conditions["linked_doctype"] = filters.linked_doctype
	or_filters = None
	if txt:
		or_filters = {
			"name": ["like", f"%{txt}%"],
			"activity": ["like", f"%{txt}%"],
			"tna_plan": ["like", f"%{txt}%"],
		}
	rows = frappe.get_list(
		"TNA Plan Activity",
		filters=conditions,
		or_filters=or_filters,
		fields=["name", "activity", "tna_plan", "planned_end"],
		start=cint(start),
		page_length=cint(page_len),
		order_by="planned_end asc",
		as_list=True,
	)
	return rows
