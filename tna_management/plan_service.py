# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt
"""Plan lifecycle: build from a template, schedule, activate, refresh health and
forecast, re-plan, change template, hold and cancel."""

import json

import frappe
from frappe import _
from frappe.utils import cint, getdate, now_datetime, today

from tna_management import assignments
from tna_management.rules import (
	RuleContext,
	default_template,
	match_responsibility,
	match_template,
	owners_from_rule,
)
from tna_management.scheduling.engine import SchedulingError, fit_to_target, forecast, schedule
from tna_management.scheduling.planner import (
	effective_duration,
	engine_rows,
	get_calendar,
	overflow_message,
	past_start_check,
	target_finish,
	warn_uncovered,
)
from tna_management.utils import DONE_STATES, get_settings, log

COPY_FROM_TEMPLATE_ROW = (
	"sequence",
	"activity",
	"predecessors",
	"offset_days",
	"alert_before_days",
	"is_milestone",
	"is_mandatory",
	"compressible",
	"duration_basis",
	"qty_per_day",
	"min_duration",
	"max_duration",
)
COPY_FROM_ACTIVITY = (
	"completion_mode",
	"linked_doctype",
	"completion_basis",
	"qty_threshold",
	"checklist_template",
)
ACTIVITY_FIELDS = [
	"name",
	"activity",
	"sequence",
	"status",
	"health",
	"duration",
	"predecessors",
	"offset_days",
	"compressible",
	"min_duration",
	"max_duration",
	"duration_basis",
	"qty_per_day",
	"planned_start",
	"planned_end",
	"actual_start",
	"actual_end",
	"forecast_start",
	"forecast_end",
	"baseline_start",
	"baseline_end",
	"delay_days",
	"progress",
	"is_milestone",
	"owner_user",
	"assigned",
]


# --------------------------------------------------------------------------- build
def create_plan(values: dict, ref_doc=None, ref_row=None, activate=False, ignore_permissions=False):
	"""Create a TNA Plan with its activities. `values` holds TNA Plan fields."""
	settings = get_settings()
	values = frappe._dict(values)
	values.company = values.company or settings.default_company or frappe.defaults.get_user_default("Company")
	ctx = RuleContext(values, ref_doc, ref_row)

	template = (
		values.tna_template
		or match_template(ctx, values.reference_doctype, values.company)
		or default_template(values.reference_doctype, values.company)
	)
	if not template:
		frappe.throw(_("No TNA Template given, and no Template Rule or default template matches."))
	values.tna_template = template
	values.responsibility_rule = values.responsibility_rule or match_responsibility(ctx, values.company)

	plan = frappe.new_doc("TNA Plan")
	plan.update(values)
	plan.flags.ignore_permissions = ignore_permissions
	plan.insert()  # TNAPlan.after_insert builds and schedules the activities

	if activate:
		activate_plan(plan.name)
	else:
		refresh_plan(plan.name)
	return frappe.get_doc("TNA Plan", plan.name)


def apply_template_defaults(plan):
	"""Fill scheduling fields left blank from the template, then TNA Settings."""
	settings = get_settings()
	template_doc = frappe.get_cached_doc("TNA Template", plan.tna_template)
	if template_doc.disabled:
		frappe.throw(_("TNA Template {0} is disabled.").format(plan.tna_template))
	plan.scheduling_direction = (
		plan.scheduling_direction or template_doc.scheduling_direction or settings.scheduling_direction
	)
	if plan.scheduling_direction == "Backward" and not plan.target_date:
		plan.scheduling_direction = "Forward"
	plan.day_mode = plan.day_mode or template_doc.day_mode or settings.day_mode
	plan.holiday_list = plan.holiday_list or template_doc.holiday_list
	if plan.buffer_days in (None, "", 0):
		plan.buffer_days = template_doc.buffer_days or settings.buffer_days or 0
	plan.template_version = template_doc.version
	if not plan.responsibility_rule:
		plan.responsibility_rule = match_responsibility(RuleContext(plan.as_dict()), plan.company)


def build_new_plan(plan):
	"""Create and schedule the activities of a freshly inserted plan."""
	template_doc = frappe.get_doc("TNA Template", plan.tna_template)
	docs = build_activities(plan, template_doc)
	apply_schedule(plan, docs)
	for doc in docs:
		doc.flags.from_plan_build = True
		doc.flags.ignore_permissions = True
		doc.insert()
	auto_complete_existing(plan, docs)
	plan.activity_count = len(docs)
	plan.db_update()
	log(plan.name, "Created", remarks=_("From template {0}").format(plan.tna_template))


def build_activities(plan, template_doc, only=None):
	"""Unsaved TNA Plan Activity docs for a template (optionally only some activities)."""
	settings = get_settings()
	owners = owners_from_rule(plan.responsibility_rule)
	docs, missing = [], []
	for row in sorted(template_doc.activities, key=lambda r: cint(r.sequence)):
		if only is not None and row.activity not in only:
			continue
		master = frappe.get_cached_doc("TNA Activity", row.activity)
		doc = frappe.new_doc("TNA Plan Activity")
		doc.tna_plan = plan.name
		for f in COPY_FROM_TEMPLATE_ROW:
			doc.set(f, row.get(f))
		for f in COPY_FROM_ACTIVITY:
			doc.set(f, master.get(f))
		doc.duration = effective_duration(row, plan.qty)
		doc.owner_role = row.owner_role or master.default_owner_role
		if master.checklist_template:
			for check in frappe.get_cached_doc("TNA Checklist Template", master.checklist_template).items:
				doc.append("checklist", {"check_item": check.check_item, "mandatory": check.mandatory})

		owner = owners.get(row.activity)
		if owner and owner.owner_user:
			doc.owner_user = owner.owner_user
			doc.backup_user = owner.backup_user
			doc.escalation_user = owner.escalation_user
			doc.owner_role = owner.owner_role or doc.owner_role
		elif settings.missing_owner_policy == "Block":
			missing.append(row.activity)
		elif settings.missing_owner_policy == "Assign Fallback Owner":
			doc.owner_user = settings.fallback_owner or plan.plan_owner
		else:
			doc.owner_user = plan.plan_owner
		set_reference_fields(doc, plan)
		docs.append(doc)

	if missing:
		frappe.throw(
			_(
				"No owner found for: {0}. Add them to a TNA Responsibility Rule ({1}) or change the policy in TNA Settings."
			).format(", ".join(missing), plan.responsibility_rule or _("none matched")),
			title=_("Missing Activity Owners"),
		)
	return docs


def set_reference_fields(doc, plan):
	for f in (
		"company",
		"reference_doctype",
		"reference_name",
		"party_type",
		"party",
		"item_code",
		"item_image",
		"target_date",
		"plan_owner",
	):
		doc.set(f, plan.get(f))
	doc.plan_status = plan.status


def _rows(docs):
	return [d.as_dict() if hasattr(d, "as_dict") else d for d in docs]


def apply_schedule(plan, docs, enforce=True):
	"""Compute planned dates on docs (in place) and plan start/end, applying the
	overflow and past-start policies from TNA Settings."""
	if not docs:
		return None
	settings = get_settings()
	cal = get_calendar(plan.day_mode, plan.holiday_list, plan.company, warn=enforce)
	rows = engine_rows(_rows(docs), plan.qty)
	direction = plan.scheduling_direction or settings.scheduling_direction
	try:
		if direction == "Backward" and plan.target_date:
			result = schedule(
				rows, cal, "Backward", target_date=getdate(plan.target_date), buffer_days=plan.buffer_days
			)
			if enforce and past_start_check(plan, result.start):
				result = schedule(rows, cal, "Forward", start_date=getdate(today()))
		else:
			start = getdate(plan.start_date or plan.order_date or today())
			result = schedule(rows, cal, "Forward", start_date=start)
			if enforce and plan.target_date:
				finish_by = target_finish(cal, plan.target_date, plan.buffer_days)
				if result.end > finish_by:
					result = _handle_overflow(plan, rows, cal, start, result, docs)
	except SchedulingError as e:
		frappe.throw(str(e), title=_("Scheduling Error"))

	by_seq = {cint(d.sequence): d for d in docs}
	for seq, slot in result.slots.items():
		d = by_seq[seq]
		d.planned_start, d.planned_end = slot.start, slot.end
		d.total_float = slot.total_float
		d.is_critical_path = 1 if slot.critical else 0
	plan.start_date = result.start
	plan.planned_end_date = result.end
	if enforce:
		warn_uncovered(cal, result.start, result.end)
	return result


def _handle_overflow(plan, rows, cal, start, result, docs):
	policy = get_settings().overflow_policy
	message = overflow_message(result.end, plan.target_date)
	if policy == "Block":
		frappe.throw(
			message + " " + _("Choose a shorter template or a later target date."),
			title=_("Plan Exceeds Target"),
		)
	if policy == "Compress":
		new_rows, fitted, ok = fit_to_target(rows, cal, start, getdate(plan.target_date), plan.buffer_days)
		by_seq = {cint(d.sequence): d for d in docs}
		for r in new_rows:
			by_seq[r["seq"]].duration = r["duration"]
		if ok:
			frappe.msgprint(
				_("Durations were shortened so the plan ends by the target date."),
				indicator="blue",
				alert=True,
			)
		else:
			frappe.msgprint(message + " " + _("Even after shortening, it does not fit."), indicator="orange")
		return fitted
	if policy == "Warn":
		frappe.msgprint(message, indicator="orange", alert=True)
	return result


def auto_complete_existing(plan, docs):
	"""Complete activities whose linked document already exists (e.g. a BOM)."""
	for doc in docs:
		if doc.completion_mode != "Linked Document" or not doc.linked_doctype:
			continue
		if not frappe.get_cached_value("TNA Activity", doc.activity, "auto_complete_if_exists"):
			continue
		existing = _existing_document(doc.linked_doctype, plan.item_code)
		if not existing:
			continue
		on = getdate(existing.creation)
		doc.append(
			"linked_documents",
			{
				"linked_doctype": doc.linked_doctype,
				"linked_name": existing.name,
				"item_code": plan.item_code,
				"document_date": on,
				"docstatus_label": "Existing",
			},
		)
		doc.status = "Completed"
		doc.actual_start = doc.actual_end = on
		doc.progress = 100
		doc.remarks = _("{0} {1} already existed when the plan was created.").format(
			_(doc.linked_doctype), existing.name
		)
		doc.flags.from_plan_build = True
		doc.save(ignore_permissions=True)
		log(
			plan.name,
			"Status Changed",
			doc,
			to_status="Completed",
			document_type=doc.linked_doctype,
			document_name=existing.name,
		)


def _existing_document(doctype, item_code):
	if not item_code:
		return None
	meta = frappe.get_meta(doctype)
	item_field = next((f for f in ("item", "item_code", "production_item") if meta.has_field(f)), None)
	if not item_field:
		return None
	filters = {item_field: item_code}
	if meta.is_submittable:
		filters["docstatus"] = 1
	if meta.has_field("is_active"):
		filters["is_active"] = 1
	order = "is_default desc, creation asc" if meta.has_field("is_default") else "creation asc"
	rows = frappe.get_all(doctype, filters=filters, fields=["name", "creation"], order_by=order, limit=1)
	return rows[0] if rows else None


# --------------------------------------------------------------------------- lifecycle
def get_activity_docs(plan_name):
	names = frappe.get_all(
		"TNA Plan Activity", filters={"tna_plan": plan_name}, pluck="name", order_by="sequence asc"
	)
	return [frappe.get_doc("TNA Plan Activity", n) for n in names]


def activate_plan(plan_name):
	plan = frappe.get_doc("TNA Plan", plan_name)
	if plan.status != "Draft":
		frappe.throw(_("Only a Draft plan can be activated."))
	docs = get_activity_docs(plan_name)
	if not docs:
		frappe.throw(_("The plan has no activities."))
	missing = [d.activity for d in docs if not d.owner_user and d.status not in DONE_STATES]
	if missing and get_settings().missing_owner_policy == "Block":
		frappe.throw(_("Set an owner for: {0}").format(", ".join(missing)))

	for d in docs:
		d.db_set(
			{"baseline_start": d.planned_start, "baseline_end": d.planned_end, "plan_status": "Planned"},
			update_modified=False,
		)
	plan.db_set(
		{
			"status": "Planned",
			"baseline_locked": 1,
			"baseline_end_date": plan.planned_end_date,
			"activated_on": now_datetime(),
		}
	)
	log(plan.name, "Activated")
	from tna_management.integrations import erpnext_mirror

	erpnext_mirror.on_activate(plan.name)
	assignments.assign_ready(plan.name)
	refresh_plan(plan.name)
	from tna_management import notifications

	notifications.plan_activated(plan.name)


def _state(status):
	if status in ("Skipped", "Cancelled"):
		return "void"
	if status == "Completed":
		return "done"
	if status in ("In Progress", "Pending Approval", "Rejected", "On Hold"):
		return "running"
	return "open"


def activity_health(a, today_, at_risk_days, preds_open):
	status = a.status
	if status in ("Skipped", "Cancelled"):
		return ""
	planned_end = getdate(a.planned_end) if a.planned_end else None
	if status == "Completed":
		if planned_end and a.actual_end and getdate(a.actual_end) > planned_end:
			return "Completed Late"
		return "Completed On Time"
	if not planned_end:
		return "On Track"
	if today_ > planned_end:
		return "Delayed"  # overdue
	if status in ("Rejected", "On Hold"):
		return "At Risk"
	if a.forecast_end and getdate(a.forecast_end) > planned_end:
		return "At Risk"  # not late yet, but the forecast says it will be
	planned_start = getdate(a.planned_start) if a.planned_start else None
	if status == "Not Started" and planned_start:
		if today_ > planned_start:
			return "At Risk"
		if preds_open and (planned_start - today_).days <= at_risk_days:
			return "At Risk"
	return "On Track"


def refresh_plan(plan_name, notify=True):
	"""Recompute forecast, health and summary for a plan. Cheap enough to run on every update."""
	plan = frappe.get_doc("TNA Plan", plan_name)
	acts = frappe.get_all(
		"TNA Plan Activity", filters={"tna_plan": plan_name}, fields=ACTIVITY_FIELDS, order_by="sequence asc"
	)
	settings = get_settings()
	today_ = getdate(today())
	if not acts:
		return

	cal = get_calendar(plan.day_mode, plan.holiday_list, plan.company, warn=False)
	rows = engine_rows(acts, plan.qty)
	by_seq = {cint(a.sequence): a for a in acts}
	for r in rows:
		a = by_seq[r["seq"]]
		r.update(
			state=_state(a.status),
			actual_start=getdate(a.actual_start) if a.actual_start else None,
			actual_end=getdate(a.actual_end) if a.actual_end else None,
			planned_start=getdate(a.planned_start) if a.planned_start else None,
			planned_end=getdate(a.planned_end) if a.planned_end else None,
		)
	base = getdate(
		plan.start_date or min((r["planned_start"] for r in rows if r["planned_start"]), default=today_)
	)
	try:
		fc = forecast(rows, cal, today_, base)
	except SchedulingError:
		fc = {}

	states = {r["seq"]: r["state"] for r in rows}
	preds = {r["seq"]: [link.seq for link in r["preds"]] for r in rows}
	shift = settings.successor_shift
	shifted, needs_replan = [], []
	for a in acts:
		seq = cint(a.sequence)
		slot = fc.get(seq)
		a.forecast_start = slot.start if slot else None
		a.forecast_end = slot.end if slot else None
		preds_open = any(states.get(p) in ("open", "running") for p in preds.get(seq, []))
		updates = {"forecast_start": a.forecast_start, "forecast_end": a.forecast_end}
		if (
			slot
			and a.status == "Not Started"
			and a.planned_start
			and plan.status in ("Planned", "In Progress")
			and slot.start > getdate(a.planned_start)
		):
			if shift == "Auto":
				updates.update(planned_start=slot.start, planned_end=slot.end)
				a.planned_start, a.planned_end = slot.start, slot.end
				shifted.append(a.activity)
			elif shift == "Suggest" and slot.end > getdate(a.planned_end):
				needs_replan.append(a.activity)
		health = activity_health(a, today_, cint(settings.at_risk_days), preds_open)
		end_for_delay = a.actual_end or a.forecast_end
		delay = (
			(getdate(end_for_delay) - getdate(a.planned_end)).days if end_for_delay and a.planned_end else 0
		)
		updates.update(
			health=health, delay_days=max(delay, 0) if a.status not in ("Skipped", "Cancelled") else 0
		)
		updates["plan_status"] = plan.status
		changed = {
			k: v
			for k, v in updates.items()
			if (getdate(a.get(k)) if k.endswith(("_start", "_end")) and a.get(k) else a.get(k)) != v
		}
		if changed or health != a.health:
			frappe.db.set_value("TNA Plan Activity", a.name, updates, update_modified=False)
		a.health = health

	live = [a for a in acts if a.status not in ("Skipped", "Cancelled")]
	done = [a for a in live if a.status == "Completed"]
	ends = [
		getdate(a.actual_end or a.forecast_end or a.planned_end)
		for a in live
		if (a.actual_end or a.forecast_end or a.planned_end)
	]
	projected = max(ends) if ends else None
	progress = (
		sum(100 if a.status == "Completed" else (a.progress or 0) for a in live) / len(live) if live else 100
	)

	status = plan.status
	if status in ("Planned", "In Progress", "Completed"):
		if live and len(done) == len(live):
			status = "Completed"
		elif any(a.status != "Not Started" for a in live):
			status = "In Progress"
		else:
			status = "Planned"
	completed_on = (
		max((getdate(a.actual_end) for a in done if a.actual_end), default=None)
		if status == "Completed"
		else None
	)

	compare = (
		getdate(plan.target_date or plan.baseline_end_date or plan.planned_end_date)
		if (plan.target_date or plan.baseline_end_date or plan.planned_end_date)
		else None
	)
	if status == "Completed":
		health = (
			"Completed Late" if compare and completed_on and completed_on > compare else "Completed On Time"
		)
	elif status in ("Draft", "Cancelled"):
		health = ""
	elif projected and compare and projected > compare:
		health = "Delayed"
	elif any(
		a.health in ("Delayed", "At Risk", "Completed Late") for a in live if a.status != "Completed"
	) or any(a.health == "Delayed" for a in live):
		health = "At Risk"
	else:
		health = "On Track"

	planned_end = max((getdate(a.planned_end) for a in live if a.planned_end), default=plan.planned_end_date)
	summary = {
		"status": status,
		"health": health,
		"progress": round(progress, 1),
		"activity_count": len(live),
		"completed_count": len(done),
		"delayed_count": len([a for a in live if a.health in ("Delayed", "Completed Late")]),
		"projected_end_date": projected,
		"planned_end_date": planned_end,
		"slack_days": (compare - projected).days if compare and projected else 0,
		"completed_on": completed_on,
	}
	if shift == "Suggest" and status not in ("Completed", "Cancelled", "Draft"):
		summary["replan_required"] = 1 if needs_replan else 0
		summary["replan_reason"] = (
			_("The forecast moves {0} activities past their planned end, starting with {1}.").format(
				len(needs_replan), ", ".join(needs_replan[:2])
			)
			if needs_replan
			else ""
		)
	old_health = plan.health
	plan.db_set(summary, update_modified=False)
	if shifted:
		log(plan.name, "Re-plan", remarks=_("Moved to the forecast: {0}").format(", ".join(shifted)))
	if notify and health != old_health and health == "Delayed":
		from tna_management import notifications

		notifications.plan_delayed(plan.name)
	frappe.publish_realtime(
		"tna_plan_refresh", {"plan": plan.name}, doctype="TNA Plan", docname=plan.name, after_commit=True
	)


# --------------------------------------------------------------------------- change control
def snapshot(plan_name):
	acts = frappe.get_all(
		"TNA Plan Activity",
		filters={"tna_plan": plan_name},
		fields=[
			"activity",
			"sequence",
			"status",
			"planned_start",
			"planned_end",
			"actual_start",
			"actual_end",
		],
		order_by="sequence asc",
	)
	return json.dumps([{k: str(v) if v is not None else None for k, v in a.items()} for a in acts], indent=1)


def create_revision(plan, revision_type, reason, previous_target=None, new_target=None):
	if not reason:
		frappe.throw(_("A reason is required to revise an active plan."))
	revision_no = cint(plan.revision_no) + 1
	rev = frappe.get_doc(
		{
			"doctype": "TNA Plan Revision",
			"tna_plan": plan.name,
			"revision_no": revision_no,
			"revision_type": revision_type,
			"reason": reason,
			"previous_target_date": previous_target or plan.target_date,
			"new_target_date": new_target or plan.target_date,
			"previous_end_date": plan.planned_end_date,
			"snapshot": snapshot(plan.name),
		}
	)
	rev.insert(ignore_permissions=True)
	plan.db_set("revision_no", revision_no)
	return rev


def reschedule(plan_name, reason=None, revision_type="Re-plan", use_forecast=False, previous_target=None):
	"""Move not-started activities to new dates. Started and finished activities keep theirs.

	use_forecast=True moves them to the current forecast; otherwise the whole plan is
	scheduled again from its start/target and the result is pushed past anything
	already late."""
	plan = frappe.get_doc("TNA Plan", plan_name)
	if plan.status in ("Completed", "Cancelled"):
		frappe.throw(_("A {0} plan cannot be re-planned.").format(_(plan.status)))
	docs = get_activity_docs(plan_name)
	revision = None
	if plan.status != "Draft":
		revision = create_revision(plan, revision_type, reason, previous_target=previous_target)

	if plan.status == "Draft":
		apply_schedule(plan, docs)
		_save_dates(docs, plan.status)
		plan.db_update()
		refresh_plan(plan_name)
		return

	if not use_forecast:
		fresh = {d.name: (d.planned_start, d.planned_end) for d in docs}
		apply_schedule(plan, docs, enforce=False)
		for d in docs:
			if d.status != "Not Started":
				d.planned_start, d.planned_end = fresh[d.name]
		_save_dates(docs, plan.status, only_open=True)
		plan.db_set("start_date", plan.start_date)
		refresh_plan(plan_name, notify=False)

	acts = frappe.get_all(
		"TNA Plan Activity",
		filters={"tna_plan": plan_name},
		fields=["name", "status", "planned_start", "forecast_start", "forecast_end", "planned_end"],
	)
	for a in acts:
		if a.status == "Not Started" and a.forecast_start and a.forecast_end:
			if getdate(a.forecast_start) != getdate(a.planned_start) or getdate(a.forecast_end) != getdate(
				a.planned_end
			):
				if use_forecast or getdate(a.forecast_start) > getdate(a.planned_start):
					frappe.db.set_value(
						"TNA Plan Activity",
						a.name,
						{"planned_start": a.forecast_start, "planned_end": a.forecast_end},
					)
	plan.db_set({"replan_required": 0, "replan_reason": ""})
	refresh_plan(plan_name)
	if revision:
		revision.db_set("new_end_date", frappe.db.get_value("TNA Plan", plan_name, "planned_end_date"))
	log(plan_name, "Re-plan", remarks=reason)


def _save_dates(docs, plan_status, only_open=False):
	for d in docs:
		if only_open and d.status != "Not Started":
			continue
		values = {
			"planned_start": d.planned_start,
			"planned_end": d.planned_end,
			"duration": d.duration,
			"total_float": d.total_float,
			"is_critical_path": d.is_critical_path,
		}
		if plan_status == "Draft":
			values.update(baseline_start=None, baseline_end=None)
		frappe.db.set_value("TNA Plan Activity", d.name, values, update_modified=False)


def change_template(plan_name, new_template, reason=None):
	plan = frappe.get_doc("TNA Plan", plan_name)
	if plan.status in ("Completed", "Cancelled"):
		frappe.throw(_("A {0} plan cannot change template.").format(_(plan.status)))
	if plan.tna_template == new_template:
		frappe.throw(_("The plan already uses {0}.").format(new_template))
	template_doc = frappe.get_doc("TNA Template", new_template)

	if plan.status == "Draft":
		for name in frappe.get_all("TNA Plan Activity", filters={"tna_plan": plan_name}, pluck="name"):
			frappe.delete_doc("TNA Plan Activity", name, ignore_permissions=True, force=True)
		plan.tna_template = new_template
		plan.template_version = template_doc.version
		docs = build_activities(plan, template_doc)
		apply_schedule(plan, docs)
		for d in docs:
			d.flags.from_plan_build = True
			d.insert(ignore_permissions=True)
		auto_complete_existing(plan, docs)
		plan.save(ignore_permissions=True)
		log(plan_name, "Template Changed", remarks=new_template)
		refresh_plan(plan_name)
		return

	create_revision(plan, "Template Change", reason or _("Template changed to {0}").format(new_template))
	existing = {d.activity: d for d in get_activity_docs(plan_name)}
	wanted = {r.activity: r for r in template_doc.activities}

	# keep matched activities (with their progress), refresh their scheduling rules
	for activity, row in wanted.items():
		doc = existing.get(activity)
		if not doc:
			continue
		for f in COPY_FROM_TEMPLATE_ROW:
			doc.set(f, row.get(f))
		doc.duration = effective_duration(row, plan.qty)
	new_docs = build_activities(plan, template_doc, only=set(wanted) - set(existing))

	# drop activities the new template does not have
	for activity, doc in existing.items():
		if activity in wanted:
			continue
		if doc.status == "Not Started" and not doc.linked_documents:
			assignments.unassign(doc)
			frappe.delete_doc("TNA Plan Activity", doc.name, ignore_permissions=True, force=True)
		else:
			doc.db_set(
				{
					"status": "Cancelled",
					"remarks": _("Removed by template change to {0}").format(new_template),
				}
			)
			assignments.unassign(doc)

	kept = [d for a, d in existing.items() if a in wanted]
	all_docs = kept + new_docs
	fresh = {}
	apply_schedule(plan, all_docs, enforce=False)
	for d in kept:
		fresh[d.name] = (d.planned_start, d.planned_end)
	for d in kept:
		values = {
			f: d.get(f) for f in (*COPY_FROM_TEMPLATE_ROW, "duration", "total_float", "is_critical_path")
		}
		if d.status == "Not Started":
			values.update(planned_start=d.planned_start, planned_end=d.planned_end)
		frappe.db.set_value("TNA Plan Activity", d.name, values, update_modified=False)
	for d in new_docs:
		d.baseline_start, d.baseline_end = d.planned_start, d.planned_end
		d.flags.from_plan_build = True
		d.insert(ignore_permissions=True)
	auto_complete_existing(plan, new_docs)

	plan.db_set(
		{
			"tna_template": new_template,
			"template_version": template_doc.version,
			"start_date": plan.start_date,
		}
	)
	log(plan_name, "Template Changed", remarks=new_template)
	assignments.assign_ready(plan_name)
	refresh_plan(plan_name)


def update_activities(plan_name, rows, reason=None):
	"""Edit durations, dependencies, offsets and owners, then reschedule."""
	plan = frappe.get_doc("TNA Plan", plan_name)
	if plan.status in ("Completed", "Cancelled"):
		frappe.throw(_("A {0} plan cannot be edited.").format(_(plan.status)))
	if plan.status != "Draft" and not reason:
		frappe.throw(_("A reason is required to edit an active plan."))
	editable = ("duration", "predecessors", "offset_days", "owner_user")
	for row in rows:
		row = frappe._dict(row)
		doc = frappe.get_doc("TNA Plan Activity", row.name)
		if doc.tna_plan != plan_name:
			frappe.throw(_("Activity {0} is not part of plan {1}.").format(row.name, plan_name))
		values = {f: row.get(f) for f in editable if f in row and row.get(f) != doc.get(f)}
		if not values:
			continue
		if "duration" in values:
			values["duration_basis"] = "Fixed"
		doc.update(values)
		doc.flags.skip_plan_refresh = True
		doc.flags.ignore_permissions = True
		doc.save()
	reschedule(plan_name, reason=reason, revision_type="Manual Edit")


def set_target_date(plan_name, target_date, reason=None, mode="Auto Re-plan"):
	plan = frappe.get_doc("TNA Plan", plan_name)
	if not target_date or getdate(target_date) == getdate(plan.target_date or "1900-01-01"):
		return
	previous = plan.target_date
	plan.db_set("target_date", target_date)
	frappe.db.set_value(
		"TNA Plan Activity", {"tna_plan": plan_name}, "target_date", target_date, update_modified=False
	)
	reason = reason or _("Target date changed from {0} to {1}").format(
		frappe.format(previous, "Date"), frappe.format(target_date, "Date")
	)
	if mode == "Auto Re-plan" or plan.status == "Draft":
		reschedule(plan_name, reason=reason, revision_type="Target Date Change", previous_target=previous)
	elif mode == "Flag For Re-plan":
		plan.db_set({"replan_required": 1, "replan_reason": reason})
		refresh_plan(plan_name)
	else:
		refresh_plan(plan_name)
	if mode in ("Notify", "Flag For Re-plan"):
		from tna_management import notifications

		notifications.target_changed(plan_name, reason)
	log(plan_name, "Dates Changed", remarks=reason)


def set_qty(plan_name, qty, replan=False):
	plan = frappe.get_doc("TNA Plan", plan_name)
	if float(qty or 0) == float(plan.qty or 0):
		return
	plan.db_set("qty", qty)
	if replan and plan.status not in ("Completed", "Cancelled"):
		for d in get_activity_docs(plan_name):
			if d.duration_basis == "Per Quantity" and d.status == "Not Started":
				d.db_set("duration", effective_duration(d, qty), update_modified=False)
		reschedule(plan_name, reason=_("Quantity changed to {0}").format(qty), revision_type="Re-plan")
	else:
		refresh_plan(plan_name)


def set_plan_status(plan_name, action, reason=None):
	plan = frappe.get_doc("TNA Plan", plan_name)
	if action == "hold":
		if plan.status not in ("Planned", "In Progress"):
			frappe.throw(_("Only a Planned or In Progress plan can be put on hold."))
		plan.db_set("status", "On Hold")
		log(plan_name, "Status Changed", from_status=plan.status, to_status="On Hold", remarks=reason)
	elif action == "resume":
		if plan.status != "On Hold":
			frappe.throw(_("The plan is not on hold."))
		plan.db_set("status", "Planned")
		log(plan_name, "Status Changed", from_status="On Hold", to_status="Planned", remarks=reason)
	elif action == "cancel":
		cancel_plan(plan_name, reason)
		return
	frappe.db.set_value(
		"TNA Plan Activity",
		{"tna_plan": plan_name},
		"plan_status",
		frappe.db.get_value("TNA Plan", plan_name, "status"),
		update_modified=False,
	)
	refresh_plan(plan_name)


def cancel_plan(plan_name, reason=None):
	plan = frappe.get_doc("TNA Plan", plan_name)
	if plan.status == "Cancelled":
		return
	for d in get_activity_docs(plan_name):
		if d.status not in DONE_STATES:
			d.db_set({"status": "Cancelled", "health": "", "plan_status": "Cancelled"})
			assignments.unassign(d)
		else:
			d.db_set("plan_status", "Cancelled", update_modified=False)
	plan.db_set({"status": "Cancelled", "health": "", "replan_required": 0})
	log(plan_name, "Cancelled", remarks=reason)
	from tna_management.integrations import erpnext_mirror

	erpnext_mirror.on_cancel(plan_name)
