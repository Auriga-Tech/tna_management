# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt
"""Rule matching for TNA Template Rules and TNA Responsibility Rules.

A condition names a field and the value(s) it must have. Fields are looked up on
the plan values first, then the reference line, then the reference document.
A dotted name follows a link: ``item.item_group``, ``party.customer_group`` or
``<any link field>.<field>``. A value may list alternatives separated by commas.
"""

import frappe
from frappe.utils import cstr, date_diff, flt, getdate


class RuleContext:
	def __init__(self, values: dict, ref_doc=None, ref_row=None):
		self.values = frappe._dict(values or {})
		self.ref_doc = ref_doc
		self.ref_row = ref_row
		self._cache = {}

	def _local(self, fieldname):
		for source in (self.values, self.ref_row, self.ref_doc):
			if source is None:
				continue
			value = source.get(fieldname)
			if value not in (None, ""):
				return value
		return None

	def _link_target(self, prefix):
		if prefix == "item":
			return "Item", self._local("item_code")
		if prefix == "party":
			return self._local("party_type"), self._local("party")
		for source in (self.ref_row, self.ref_doc):
			if source is None:
				continue
			df = frappe.get_meta(source.doctype).get_field(prefix)
			if df and df.fieldtype == "Link" and source.get(prefix):
				return df.options, source.get(prefix)
		meta = frappe.get_meta("TNA Plan")
		df = meta.get_field(prefix)
		if df and df.fieldtype == "Link":
			return df.options, self.values.get(prefix)
		return None, None

	def get(self, fieldname):
		fieldname = cstr(fieldname).strip()
		if fieldname in self._cache:
			return self._cache[fieldname]
		if "." in fieldname:
			prefix, target = fieldname.split(".", 1)
			doctype, name = self._link_target(prefix)
			value = frappe.get_cached_value(doctype, name, target) if doctype and name else None
		else:
			value = self._local(fieldname)
			if (
				value is None
				and fieldname in ("customer_group", "territory")
				and self._local("party_type") == "Customer"
			):
				value = frappe.get_cached_value("Customer", self._local("party"), fieldname)
			if value is None and fieldname == "supplier_group" and self._local("party_type") == "Supplier":
				value = frappe.get_cached_value("Supplier", self._local("party"), fieldname)
		self._cache[fieldname] = value
		return value


def condition_matches(ctx: RuleContext, field_name, field_value) -> bool:
	actual = cstr(ctx.get(field_name)).strip().casefold()
	wanted = [v.strip().casefold() for v in cstr(field_value).split(",") if v.strip()]
	return actual in wanted


def _conditions_by_parent(doctype, names):
	rows = frappe.get_all(
		"TNA Rule Condition",
		filters={"parenttype": doctype, "parent": ["in", names]},
		fields=["parent", "field_name", "field_value"],
	)
	out = {}
	for row in rows:
		out.setdefault(row.parent, []).append(row)
	return out


def _best(candidates, conditions, ctx):
	best, best_score = None, None
	for rule in candidates:
		conds = conditions.get(rule.name, [])
		if all(condition_matches(ctx, c.field_name, c.field_value) for c in conds):
			score = (len(conds), rule.priority or 0)
			if best_score is None or score > best_score:
				best, best_score = rule, score
	return best


def match_template(ctx: RuleContext, reference_doctype=None, company=None):
	"""The TNA Template chosen by the best matching TNA Template Rule, or None."""
	rules = frappe.get_all(
		"TNA Template Rule",
		filters={"disabled": 0},
		fields=[
			"name",
			"tna_template",
			"priority",
			"reference_doctype",
			"company",
			"min_qty",
			"max_qty",
			"min_lead_days",
			"max_lead_days",
		],
	)
	qty = flt(ctx.get("qty"))
	start, target = ctx.get("order_date") or ctx.get("start_date"), ctx.get("target_date")
	lead = date_diff(getdate(target), getdate(start)) if start and target else None
	candidates = []
	for rule in rules:
		if rule.reference_doctype and reference_doctype and rule.reference_doctype != reference_doctype:
			continue
		if rule.company and company and rule.company != company:
			continue
		if (rule.min_qty and qty < rule.min_qty) or (rule.max_qty and qty > rule.max_qty):
			continue
		if lead is not None and (
			(rule.min_lead_days and lead < rule.min_lead_days)
			or (rule.max_lead_days and lead > rule.max_lead_days)
		):
			continue
		if frappe.db.get_value("TNA Template", rule.tna_template, "disabled"):
			continue
		candidates.append(rule)
	if not candidates:
		return None
	best = _best(candidates, _conditions_by_parent("TNA Template Rule", [r.name for r in candidates]), ctx)
	return best.tna_template if best else None


def default_template(reference_doctype=None, company=None):
	settings = frappe.get_cached_doc("TNA Settings")
	for row in settings.reference_doctypes:
		if row.reference_doctype == reference_doctype and row.default_template:
			return row.default_template
	filters = {"is_default": 1, "disabled": 0}
	templates = frappe.get_all("TNA Template", filters=filters, fields=["name", "company"])
	for t in templates:
		if not t.company or t.company == company:
			return t.name
	return None


def match_responsibility(ctx: RuleContext, company=None):
	"""The best matching TNA Responsibility Rule name, or None."""
	rules = frappe.get_all(
		"TNA Responsibility Rule", filters={"disabled": 0}, fields=["name", "priority", "company"]
	)
	rules = [r for r in rules if not r.company or not company or r.company == company]
	if not rules:
		return None
	best = _best(rules, _conditions_by_parent("TNA Responsibility Rule", [r.name for r in rules]), ctx)
	return best.name if best else None


def owners_from_rule(rule_name):
	"""{activity: row} from a TNA Responsibility Rule."""
	if not rule_name:
		return {}
	rows = frappe.get_all(
		"TNA Responsibility Rule Item",
		filters={"parent": rule_name, "parenttype": "TNA Responsibility Rule"},
		fields=["activity", "owner_user", "backup_user", "escalation_user", "owner_role"],
	)
	return {r.activity: r for r in rows}
