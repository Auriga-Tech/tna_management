# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt
"""Frappe-side scheduling: calendars from Holiday Lists, and engine input built
from templates or plan activities."""

import math

import frappe
from frappe import _
from frappe.utils import add_days, getdate, today

from tna_management.scheduling.engine import Calendar, SchedulingError, parse_predecessors
from tna_management.utils import get_settings


def resolve(plan_or_template, field, settings_field=None):
	"""A value from the plan/template, falling back to TNA Settings."""
	value = plan_or_template.get(field) if plan_or_template else None
	if value in (None, ""):
		value = get_settings().get(settings_field or field)
	return value


def get_holiday_list(company=None, explicit=None):
	if explicit:
		return explicit
	settings_list = get_settings().holiday_list
	if settings_list:
		return settings_list
	if company:
		return frappe.get_cached_value("Company", company, "default_holiday_list")
	return None


def get_calendar(day_mode=None, holiday_list=None, company=None, warn=True) -> Calendar:
	settings = get_settings()
	count_start_day = bool(settings.count_start_day)
	day_mode = day_mode or settings.day_mode
	if day_mode != "Working Days":
		return Calendar(count_start_day=count_start_day)
	name = get_holiday_list(company, holiday_list)
	if not name:
		if warn:
			frappe.msgprint(
				_(
					"No Holiday List found in the plan, TNA Settings or the company, so every day counts as a working day."
				),
				indicator="orange",
				alert=True,
			)
		return Calendar(count_start_day=count_start_day)
	holidays = frappe.get_all("Holiday", filters={"parent": name}, pluck="holiday_date")
	cal = Calendar(holidays, count_start_day=count_start_day)
	cal.holiday_list = name
	cal.covers = frappe.db.get_value("Holiday List", name, ["from_date", "to_date"])
	return cal


def warn_uncovered(cal: Calendar, start, end):
	covers = getattr(cal, "covers", None)
	if not covers or not start or not end:
		return
	from_date, to_date = covers
	if getdate(start) < getdate(from_date) or getdate(end) > getdate(to_date):
		frappe.msgprint(
			_(
				"Holiday List {0} covers {1} to {2}, but the plan runs {3} to {4}. Days outside it count as working days."
			).format(
				cal.holiday_list,
				frappe.format(from_date, "Date"),
				frappe.format(to_date, "Date"),
				frappe.format(start, "Date"),
				frappe.format(end, "Date"),
			),
			indicator="orange",
			alert=True,
		)


def effective_duration(row, qty=None) -> int:
	"""Duration in days for a template/plan row, honouring per-quantity rules."""
	duration = int(row.get("duration") or 0)
	if row.get("duration_basis") == "Per Quantity" and row.get("qty_per_day") and qty:
		duration = math.ceil(float(qty) / float(row.get("qty_per_day")))
		if row.get("min_duration"):
			duration = max(duration, int(row.get("min_duration")))
		if row.get("max_duration"):
			duration = min(duration, int(row.get("max_duration")))
	return max(duration, 0)


def engine_rows(rows, qty=None):
	"""Turn template or plan activity rows into engine dicts."""
	out = []
	for row in rows:
		try:
			preds = parse_predecessors(row.get("predecessors"))
		except SchedulingError as e:
			frappe.throw(_("Row {0} ({1}): {2}").format(row.get("sequence"), row.get("activity"), e))
		out.append(
			{
				"seq": int(row.get("sequence")),
				"duration": effective_duration(row, qty),
				"preds": preds,
				"offset": int(row.get("offset_days") or 0),
				"compressible": bool(row.get("compressible", 1)),
				"min_duration": row.get("min_duration"),
			}
		)
	return out


def past_start_check(plan, start):
	"""Apply the past-start policy to a backward plan. Return True when the plan
	should be rescheduled forward from today."""
	if not start or getdate(start) >= getdate(today()):
		return False
	policy = get_settings().past_start_policy
	message = _("The schedule needs to start on {0}, which is in the past.").format(
		frappe.format(start, "Date")
	)
	if policy == "Block":
		frappe.throw(
			message + " " + _("Choose a shorter template or a later target date."),
			title=_("Not Enough Lead Time"),
		)
	if policy == "Shift To Today":
		return True
	frappe.msgprint(message, indicator="orange", alert=True)
	return False


def overflow_message(end, target):
	return _("The plan ends on {0}, after the target date {1}.").format(
		frappe.format(end, "Date"), frappe.format(target, "Date")
	)


def target_finish(cal, target, buffer_days):
	return cal.prev_working(cal.add(getdate(target), -int(buffer_days or 0)))


def today_date():
	return getdate(today())


def date_range_text(start, end):
	return f"{frappe.format(start, 'Date')} – {frappe.format(end, 'Date')}"


__all__ = [
	"add_days",
	"effective_duration",
	"engine_rows",
	"get_calendar",
	"overflow_message",
	"past_start_check",
	"resolve",
	"target_finish",
	"warn_uncovered",
]
