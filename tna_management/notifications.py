# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt
"""Reminders, overdue escalation, daily digest and event notifications.

Channels follow TNA Settings: a system notification (Notification Log of type
Alert, which never sends its own email) and/or a direct email."""

import frappe
from frappe import _
from frappe.utils import add_days, cint, escape_html, get_url_to_form, getdate, now_datetime, today

from tna_management.utils import DONE_STATES, LIVE_PLAN_STATES, get_settings, is_enabled, log


def _on():
	return is_enabled() and get_settings().enable_notifications


def notify(users, subject, message="", doctype=None, name=None):
	if not _on():
		return
	settings = get_settings()
	users = sorted({u for u in (users or []) if u and u not in ("Administrator", "Guest")})
	if not users:
		return
	if settings.notify_in_system:
		for user in users:
			frappe.get_doc(
				{
					"doctype": "Notification Log",
					"for_user": user,
					"type": "Alert",
					"document_type": doctype,
					"document_name": name,
					"subject": subject,
					"email_content": message,
					"from_user": frappe.session.user if frappe.session.user != "Guest" else None,
				}
			).insert(ignore_permissions=True)
	if settings.notify_by_email:
		link = (
			f'<p><a href="{get_url_to_form(doctype, name)}">{escape_html(name)}</a></p>'
			if doctype and name
			else ""
		)
		frappe.sendmail(
			recipients=users,
			subject=frappe.utils.strip_html(subject),
			message=f"<p>{subject}</p>{message or ''}{link}",
			reference_doctype=doctype,
			reference_name=name,
			delayed=True,
		)


def users_with_role(role):
	if not role:
		return []
	return frappe.get_all(
		"Has Role",
		filters={"role": role, "parenttype": "User", "parent": ["not in", ("Administrator", "Guest")]},
		pluck="parent",
		distinct=True,
	)


def manager_of(user):
	employee = frappe.db.get_value("Employee", {"user_id": user, "status": "Active"}, "reports_to")
	return frappe.db.get_value("Employee", employee, "user_id") if employee else None


def _title(plan_name):
	return frappe.db.get_value("TNA Plan", plan_name, "plan_title") or plan_name


# ---------------------------------------------------------------- events
def plan_activated(plan_name):
	plan = frappe.db.get_value("TNA Plan", plan_name, ["plan_owner", "plan_title"], as_dict=True)
	notify(
		[plan.plan_owner],
		_("TNA Plan {0} is active").format(f"<b>{escape_html(plan.plan_title or plan_name)}</b>"),
		doctype="TNA Plan",
		name=plan_name,
	)


def plan_delayed(plan_name):
	plan = frappe.db.get_value(
		"TNA Plan", plan_name, ["plan_owner", "projected_end_date", "target_date"], as_dict=True
	)
	notify(
		[plan.plan_owner],
		_("TNA Plan {0} is forecast to finish on {1}, after its target {2}").format(
			f"<b>{escape_html(_title(plan_name))}</b>",
			frappe.format(plan.projected_end_date, "Date"),
			frappe.format(plan.target_date, "Date"),
		),
		doctype="TNA Plan",
		name=plan_name,
	)


def target_changed(plan_name, reason):
	notify(
		[frappe.db.get_value("TNA Plan", plan_name, "plan_owner")],
		_("Target date changed on TNA Plan {0}").format(f"<b>{escape_html(_title(plan_name))}</b>"),
		escape_html(reason or ""),
		"TNA Plan",
		plan_name,
	)


def approval_requested(act):
	role = frappe.get_cached_value("TNA Activity", act.activity, "approver_role")
	users = users_with_role(role) or users_with_role("TNA Manager")
	notify(
		users,
		_("Approval needed: {0} on {1} (round {2})").format(
			f"<b>{escape_html(act.activity)}</b>", escape_html(_title(act.tna_plan)), act.approval_round
		),
		doctype="TNA Plan Activity",
		name=act.name,
	)


def approval_decided(act, approved, comments=None):
	subject = (_("Approved: {0} on {1}") if approved else _("Rejected: {0} on {1}")).format(
		f"<b>{escape_html(act.activity)}</b>", escape_html(_title(act.tna_plan))
	)
	notify(
		[act.owner_user, act.backup_user], subject, escape_html(comments or ""), "TNA Plan Activity", act.name
	)


# ---------------------------------------------------------------- scheduled
def _open_activities(extra_filters=None):
	filters = {
		"status": ["not in", DONE_STATES],
		"plan_status": ["in", LIVE_PLAN_STATES],
		"planned_end": ["is", "set"],
	}
	filters.update(extra_filters or {})
	return frappe.get_all(
		"TNA Plan Activity",
		filters=filters,
		fields=[
			"name",
			"tna_plan",
			"activity",
			"status",
			"owner_user",
			"backup_user",
			"escalation_user",
			"plan_owner",
			"planned_end",
			"alert_before_days",
			"escalation_level",
			"last_reminder_on",
		],
	)


def daily():
	"""Refresh health of open plans, then send due-soon and overdue reminders and escalate."""
	if not is_enabled():
		return
	from tna_management.plan_service import refresh_plan

	for plan in frappe.get_all("TNA Plan", filters={"status": ["in", LIVE_PLAN_STATES]}, pluck="name"):
		try:
			refresh_plan(plan)
			frappe.db.commit()
		except Exception:
			frappe.db.rollback()
			frappe.log_error(title=_("TNA Management: could not refresh plan {0}").format(plan))

	if not _on():
		return
	settings = get_settings()
	today_ = getdate(today())
	levels = sorted(settings.escalation_levels, key=lambda r: cint(r.after_days_overdue))
	for a in _open_activities():
		planned_end = getdate(a.planned_end)
		days_left = (planned_end - today_).days
		remind_before = cint(a.alert_before_days) or cint(settings.remind_before_days)
		label = f"<b>{escape_html(a.activity)}</b> · {escape_html(_title(a.tna_plan))}"
		if days_left >= 0:
			if days_left == remind_before or days_left == 0:
				when = _("today") if days_left == 0 else _("in {0} days").format(days_left)
				notify(
					[a.owner_user],
					_("Due {0}: {1}").format(when, label),
					doctype="TNA Plan Activity",
					name=a.name,
				)
			continue

		overdue = -days_left
		every = max(cint(settings.overdue_reminder_every), 1)
		last = getdate(a.last_reminder_on) if a.last_reminder_on else None
		if not last or (today_ - last).days >= every:
			notify(
				[a.owner_user, a.backup_user],
				_("Overdue by {0} days: {1}").format(overdue, label),
				doctype="TNA Plan Activity",
				name=a.name,
			)
			frappe.db.set_value(
				"TNA Plan Activity", a.name, "last_reminder_on", today_, update_modified=False
			)

		level_index = cint(a.escalation_level)
		for idx, level in enumerate(levels, start=1):
			if idx <= level_index or overdue < cint(level.after_days_overdue):
				continue
			recipients = _escalation_recipients(level, a)
			notify(
				recipients,
				_("Escalation (level {0}): {1} is overdue by {2} days").format(idx, label, overdue),
				_("Owner: {0}").format(escape_html(a.owner_user or _("not set"))),
				"TNA Plan Activity",
				a.name,
			)
			frappe.db.set_value("TNA Plan Activity", a.name, "escalation_level", idx, update_modified=False)
			log(
				a.tna_plan,
				"Escalation",
				frappe.get_doc("TNA Plan Activity", a.name),
				remarks=", ".join(recipients) or _("no recipient"),
			)
	frappe.db.commit()


def _escalation_recipients(level, a):
	if level.notify == "Plan Owner":
		return [a.plan_owner]
	if level.notify == "Owner's Manager":
		return [manager_of(a.owner_user)] if a.owner_user else []
	if level.notify == "Escalation User":
		return [a.escalation_user]
	if level.notify == "Role":
		return users_with_role(level.role)
	return [level.user]


def hourly():
	"""Send the daily digest at the configured hour, once per day."""
	if not _on():
		return
	settings = get_settings()
	if not settings.send_daily_digest or now_datetime().hour != cint(settings.digest_hour):
		return
	key = f"tna_management:digest:{today()}"
	if frappe.cache.get_value(key):
		return
	frappe.cache.set_value(key, 1, expires_in_sec=60 * 60 * 26)
	send_digest()


def send_digest():
	today_ = getdate(today())
	week = add_days(today_, 7)
	by_user = {}
	for a in _open_activities({"owner_user": ["is", "set"]}):
		bucket = (
			"overdue"
			if getdate(a.planned_end) < today_
			else "today"
			if getdate(a.planned_end) == today_
			else "week"
			if getdate(a.planned_end) <= getdate(week)
			else None
		)
		if bucket:
			by_user.setdefault(a.owner_user, {"overdue": [], "today": [], "week": []})[bucket].append(a)

	settings = get_settings()
	for user, buckets in by_user.items():
		sections = []
		for key, title in (
			("overdue", _("Overdue")),
			("today", _("Due today")),
			("week", _("Due in the next 7 days")),
		):
			rows = buckets[key]
			if not rows:
				continue
			items = "".join(
				f'<li><a href="{get_url_to_form("TNA Plan Activity", a.name)}">{escape_html(a.activity)}</a>'
				f" · {escape_html(_title(a.tna_plan))} · {frappe.format(a.planned_end, 'Date')}</li>"
				for a in sorted(rows, key=lambda r: r.planned_end)
			)
			sections.append(f"<h4>{title} ({len(rows)})</h4><ul>{items}</ul>")
		subject = _("Your TNA activities: {0} overdue, {1} due today").format(
			len(buckets["overdue"]), len(buckets["today"])
		)
		if settings.notify_by_email:
			frappe.sendmail(recipients=[user], subject=subject, message="".join(sections), delayed=True)
		if settings.notify_in_system:
			frappe.get_doc(
				{
					"doctype": "Notification Log",
					"for_user": user,
					"type": "Alert",
					"subject": subject,
					"email_content": "".join(sections),
				}
			).insert(ignore_permissions=True)
