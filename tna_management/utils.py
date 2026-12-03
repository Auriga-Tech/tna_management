# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.utils import getdate, today

DONE_STATES = ("Completed", "Skipped", "Cancelled")
OPEN_PLAN_STATES = ("Planned", "In Progress", "On Hold")
LIVE_PLAN_STATES = ("Planned", "In Progress")
MANAGER_ROLES = ("TNA Manager", "System Manager")
PLANNER_ROLES = ("TNA Manager", "TNA Planner", "System Manager")


def get_settings():
	return frappe.get_cached_doc("TNA Settings")


def is_enabled() -> bool:
	try:
		return bool(get_settings().enabled)
	except frappe.DoesNotExistError:
		return False


def is_manager(user=None) -> bool:
	return bool(set(MANAGER_ROLES) & set(frappe.get_roles(user)))


def is_planner(user=None) -> bool:
	return bool(set(PLANNER_ROLES) & set(frappe.get_roles(user)))


def has_field(doctype: str, fieldname: str) -> bool:
	if not fieldname:
		return False
	if fieldname in frappe.model.default_fields:
		return True
	return bool(frappe.get_meta(doctype).has_field(fieldname))


def doc_date(doc, fieldname: str | None = None):
	"""The business date of a document: the configured field, else posting/transaction date, else today."""
	for f in (fieldname, "posting_date", "transaction_date", "schedule_date", "report_date"):
		if f and doc.get(f):
			return getdate(doc.get(f))
	return getdate(today())


def log(plan, event, activity_doc=None, **kw):
	"""Append an immutable TNA Activity Log entry."""
	entry = frappe.get_doc(
		{
			"doctype": "TNA Activity Log",
			"tna_plan": plan,
			"tna_plan_activity": activity_doc.name if activity_doc else None,
			"activity": activity_doc.activity if activity_doc else None,
			"event": event,
			"user": frappe.session.user,
			"log_date": getdate(today()),
			**kw,
		}
	)
	entry.flags.ignore_permissions = True
	entry.insert()
	return entry


def throw_if_disabled():
	if not is_enabled():
		frappe.throw(_("TNA Management is disabled in TNA Settings."))


def has_app_permission():
	"""Show TNA Management on the apps screen to anyone with a TNA role."""
	roles = set(frappe.get_roles())
	return bool(roles & {"TNA Manager", "TNA Planner", "TNA Activity Owner", "TNA Viewer", "System Manager"})
