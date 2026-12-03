# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt

import frappe

from tna_management.utils import get_settings, is_planner


def activity_has_permission(doc, ptype=None, user=None, debug=False):
	"""Owners update only their own activities when TNA Settings say so."""
	if ptype not in ("write", "submit", "cancel", "delete"):
		return True
	user = user or frappe.session.user
	if user == "Administrator" or is_planner(user):
		return True
	try:
		if not get_settings().owner_only_updates:
			return True
	except frappe.DoesNotExistError:
		return True
	return user in (doc.owner_user, doc.backup_user)


def plan_query_conditions(user=None):
	return _restrict("`tabTNA Plan`.name", user)


def activity_query_conditions(user=None):
	return _restrict("`tabTNA Plan Activity`.tna_plan", user)


def _restrict(plan_column, user=None):
	user = user or frappe.session.user
	if user == "Administrator":
		return ""
	roles = set(frappe.get_roles(user))
	if roles & {"TNA Manager", "System Manager", "TNA Viewer"}:
		return ""
	try:
		if not get_settings().restrict_plans_to_owner:
			return ""
	except frappe.DoesNotExistError:
		return ""
	u = frappe.db.escape(user)
	return (
		f"({plan_column} in (select name from `tabTNA Plan` where plan_owner = {u})"
		f" or {plan_column} in (select tna_plan from `tabTNA Plan Activity` where owner_user = {u} or backup_user = {u}))"
	)
