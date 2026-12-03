# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, date_diff, getdate, now_datetime, today

from tna_management import assignments
from tna_management.scheduling.engine import SchedulingError, parse_predecessors
from tna_management.utils import DONE_STATES, get_settings, is_manager, is_planner, log

OPEN_STATES = ("Not Started", "In Progress", "Pending Approval", "Rejected", "On Hold")


class TNAPlanActivity(Document):
	def autoname(self):
		base = f"{self.tna_plan}-{cint(self.sequence):03d}"
		name, n = base, 1
		while frappe.db.exists("TNA Plan Activity", name):
			n += 1
			name = f"{base}-{n}"
		self.name = name

	def validate(self):
		self.validate_predecessor_syntax()
		if self.flags.from_plan_build:
			self.set_derived()
			return
		self.prev = self.get_doc_before_save()
		self.validate_plan_state()
		self.stamp_actual_dates()
		self.validate_actual_dates()
		self.validate_transition()
		self.update_checklist_stamps()
		self.set_derived()

	# ------------------------------------------------------------ validation
	def validate_predecessor_syntax(self):
		try:
			parse_predecessors(self.predecessors)
		except SchedulingError as e:
			frappe.throw(str(e))

	@property
	def status_changed(self):
		return bool(self.prev and self.prev.status != self.status)

	def validate_plan_state(self):
		if not self.status_changed or self.flags.from_plan_action:
			return
		plan_status = frappe.db.get_value("TNA Plan", self.tna_plan, "status")
		if plan_status == "Draft":
			frappe.throw(_("Activate TNA Plan {0} before updating its activities.").format(self.tna_plan))
		if plan_status == "On Hold":
			frappe.throw(_("TNA Plan {0} is on hold.").format(self.tna_plan))
		if plan_status in ("Cancelled", "Completed") and self.status not in DONE_STATES:
			frappe.throw(_("TNA Plan {0} is {1}.").format(self.tna_plan, _(plan_status)))

	def stamp_actual_dates(self):
		if not self.status_changed:
			return
		if self.status in ("In Progress", "Pending Approval", "Completed") and not self.actual_start:
			self.actual_start = self.actual_end if self.status == "Completed" and self.actual_end else today()
		if self.status == "Completed" and not self.actual_end:
			self.actual_end = today()
		if self.status in ("Not Started",):
			self.actual_start = None
			self.actual_end = None
		if self.status in OPEN_STATES and self.status != "Not Started" and self.prev.status == "Completed":
			self.actual_end = None

	def validate_actual_dates(self):
		if self.flags.from_linking:
			return
		settings = get_settings()
		today_ = getdate(today())
		for field in ("actual_start", "actual_end"):
			value = self.get(field)
			if not value or (self.prev and self.prev.get(field) == value):
				continue
			label = self.meta.get_label(field)
			value = getdate(value)
			if value > today_:
				frappe.throw(_("{0} cannot be in the future.").format(label))
			if value < today_ and not is_manager():
				if not settings.allow_backdated_actuals:
					frappe.throw(
						_("{0} must be today. Back-dated entries are switched off in TNA Settings.").format(
							label
						)
					)
				if settings.max_backdate_days and date_diff(today_, value) > cint(settings.max_backdate_days):
					frappe.throw(
						_("{0} can be at most {1} days in the past.").format(
							label, settings.max_backdate_days
						)
					)
		if self.actual_start and self.actual_end and getdate(self.actual_end) < getdate(self.actual_start):
			frappe.throw(_("Actual End cannot be before Actual Start."))

	def validate_transition(self):
		if not self.status_changed:
			return
		old, new = self.prev.status, self.status
		if self.flags.from_plan_action:
			return
		if old in DONE_STATES and new not in DONE_STATES and not is_planner():
			frappe.throw(_("Only a TNA Planner or Manager can reopen an activity."))
		if new in ("In Progress", "Pending Approval", "Completed") and old in ("Not Started", "On Hold"):
			self.check_predecessors()
		if new == "Completed":
			self.validate_completion()
		elif new == "Skipped":
			if self.is_mandatory:
				frappe.throw(_("{0} is mandatory and cannot be skipped.").format(self.activity))
			if not get_settings().allow_skip:
				frappe.throw(_("Skipping activities is switched off in TNA Settings."))
			if not self.remarks:
				frappe.throw(_("Give a reason in Remarks to skip this activity."))
		elif new == "Pending Approval" and self.completion_mode != "Approval":
			frappe.throw(_("Only approval activities can be sent for approval."))

	def check_predecessors(self):
		policy = get_settings().predecessor_enforcement
		if policy == "Off":
			return
		try:
			links = parse_predecessors(self.predecessors)
		except SchedulingError:
			return
		if not links:
			return
		open_preds = frappe.get_all(
			"TNA Plan Activity",
			filters={
				"tna_plan": self.tna_plan,
				"sequence": ["in", [link.seq for link in links if link.type in ("FS", "FF")]],
				"status": ["not in", DONE_STATES],
			},
			pluck="activity",
		)
		if not open_preds:
			return
		message = _("{0} starts before its predecessors are finished: {1}").format(
			self.activity, ", ".join(open_preds)
		)
		if policy == "Block" and not self.flags.from_linking:
			frappe.throw(message, title=_("Predecessors Open"))
		frappe.msgprint(message, indicator="orange", alert=True)

	def validate_completion(self):
		settings = get_settings()
		master = frappe.get_cached_doc("TNA Activity", self.activity)
		if self.completion_mode == "Approval" and not self.flags.from_approval and not is_manager():
			frappe.throw(_("{0} completes when it is approved. Use Send for Approval.").format(self.activity))
		missing = [c.check_item for c in self.checklist if c.mandatory and not c.checked]
		if missing:
			frappe.throw(
				_("Complete the mandatory checks first: {0}").format(", ".join(missing)),
				title=_("Checklist Incomplete"),
			)
		if self.flags.from_linking or self.flags.from_approval:
			return
		if master.requires_attachment and not frappe.db.exists(
			"File", {"attached_to_doctype": self.doctype, "attached_to_name": self.name}
		):
			frappe.throw(_("Attach a file to complete {0}.").format(self.activity))
		if (master.requires_remarks or settings.remarks_mandatory_on_completion) and not self.remarks:
			frappe.throw(_("Add Remarks to complete {0}.").format(self.activity))
		if (
			settings.delay_reason_mandatory
			and self.planned_end
			and self.actual_end
			and getdate(self.actual_end) > getdate(self.planned_end)
			and not self.delay_reason
		):
			frappe.throw(
				_("{0} finished after its planned end. Select a Delay Reason.").format(self.activity),
				title=_("Delay Reason Needed"),
			)

	def update_checklist_stamps(self):
		before = {c.name: c.checked for c in (self.prev.checklist if self.prev else [])}
		for c in self.checklist:
			if c.checked and not before.get(c.name):
				c.checked_by = frappe.session.user
				c.checked_on = now_datetime()
			elif not c.checked:
				c.checked_by = None
				c.checked_on = None

	def set_derived(self):
		if self.actual_start and self.actual_end:
			self.actual_duration = date_diff(self.actual_end, self.actual_start) + 1
		else:
			self.actual_duration = 0
		if self.status == "Completed":
			self.progress = 100
		elif self.status == "Not Started" and not self.linked_documents:
			self.progress = 0

	# ------------------------------------------------------------ side effects
	def on_update(self):
		if self.flags.from_plan_build:
			return
		prev = self.get_doc_before_save()
		if not prev:
			return
		if prev.status != self.status:
			log(
				self.tna_plan,
				"Status Changed",
				self,
				from_status=prev.status,
				to_status=self.status,
				delay_reason=self.delay_reason,
				remarks=self.remarks if self.status in ("Completed", "Skipped") else None,
			)
			if self.status in DONE_STATES:
				assignments.unassign(self)
				if self.status != "Cancelled":
					assignments.assign_ready(self.tna_plan)
			elif prev.status in DONE_STATES and not self.assigned:
				assignments.assign(self)
		if prev.owner_user != self.owner_user and self.status not in DONE_STATES:
			assignments.reassign(self, prev.owner_user)
		date_fields = ("planned_start", "planned_end", "actual_start", "actual_end")
		if prev.status == self.status and any(prev.get(f) != self.get(f) for f in date_fields):
			log(
				self.tna_plan,
				"Dates Changed",
				self,
				remarks=", ".join(
					f"{self.meta.get_label(f)}: {self.get(f)}"
					for f in date_fields
					if prev.get(f) != self.get(f)
				),
			)

		from tna_management.integrations import erpnext_mirror

		erpnext_mirror.sync_activity(self)
		if not self.flags.skip_plan_refresh:
			from tna_management.plan_service import refresh_plan

			refresh_plan(self.tna_plan)

	def on_trash(self):
		plan_status = frappe.db.get_value("TNA Plan", self.tna_plan, "status")
		if (
			plan_status not in ("Draft", None)
			and not self.flags.from_plan_action
			and not frappe.flags.in_plan_delete
			and not is_manager()
		):
			frappe.throw(_("Activities of an active plan cannot be deleted. Skip or cancel them instead."))
		assignments.unassign(self)


# ---------------------------------------------------------------- whitelisted actions
def _get(name, ptype="write"):
	doc = frappe.get_doc("TNA Plan Activity", name)
	doc.check_permission(ptype)
	return doc


@frappe.whitelist()
def set_status(
	name, status, actual_date=None, remarks=None, delay_reason=None, delay_remarks=None, progress=None
):
	"""Quick status update used by the form, list and bulk dialogs."""
	doc = _get(name)
	doc.status = status
	if status in ("In Progress",) and actual_date:
		doc.actual_start = actual_date
	if status == "Completed" and actual_date:
		doc.actual_end = actual_date
		if not doc.actual_start or getdate(doc.actual_start) > getdate(actual_date):
			doc.actual_start = actual_date
	if remarks:
		doc.remarks = remarks
	if delay_reason:
		doc.delay_reason = delay_reason
	if delay_remarks:
		doc.delay_remarks = delay_remarks
	if progress not in (None, ""):
		doc.progress = progress
	doc.save()
	return doc.status


@frappe.whitelist()
def bulk_set_status(names, status, actual_date=None, remarks=None, delay_reason=None):
	names = frappe.parse_json(names)
	done, failed = [], []
	for name in names:
		try:
			set_status(name, status, actual_date, remarks, delay_reason)
			done.append(name)
		except Exception as e:
			frappe.clear_last_message()
			failed.append({"name": name, "error": frappe.utils.strip_html(str(e))})
	return {"done": done, "failed": failed}


@frappe.whitelist()
def send_for_approval(name, remarks=None):
	doc = _get(name)
	if doc.completion_mode != "Approval":
		frappe.throw(_("{0} is not an approval activity.").format(doc.activity))
	if doc.status not in ("Not Started", "In Progress", "Rejected"):
		frappe.throw(_("{0} cannot be sent for approval from {1}.").format(doc.activity, _(doc.status)))
	max_rounds = cint(frappe.get_cached_value("TNA Activity", doc.activity, "max_approval_rounds"))
	next_round = cint(doc.approval_round) + 1
	if max_rounds and next_round > max_rounds:
		frappe.msgprint(
			_("This is round {0}, beyond the usual maximum of {1}.").format(next_round, max_rounds),
			indicator="orange",
		)
	doc.approval_round = next_round
	doc.append(
		"approval_rounds",
		{
			"round": next_round,
			"result": "Pending",
			"submitted_by": frappe.session.user,
			"submitted_on": now_datetime(),
			"comments": remarks,
		},
	)
	doc.status = "Pending Approval"
	doc.save()
	from tna_management import notifications

	notifications.approval_requested(doc)
	return doc.approval_round


def _check_approver(doc):
	role = frappe.get_cached_value("TNA Activity", doc.activity, "approver_role")
	if is_manager() or (role and role in frappe.get_roles()):
		return
	frappe.throw(
		_("Only users with the {0} role can decide this approval.").format(role or "TNA Manager"),
		frappe.PermissionError,
	)


@frappe.whitelist()
def decide_approval(name, approved, comments=None, actual_date=None):
	doc = frappe.get_doc("TNA Plan Activity", name)
	_check_approver(doc)
	if doc.status != "Pending Approval":
		frappe.throw(_("{0} is not waiting for approval.").format(doc.activity))
	approved = cint(approved)
	if not approved and not comments:
		frappe.throw(_("Give the reason for rejecting."))
	current = next((r for r in reversed(doc.approval_rounds) if r.result == "Pending"), None)
	if current:
		current.result = "Approved" if approved else "Rejected"
		current.decided_by = frappe.session.user
		current.decided_on = now_datetime()
		if comments:
			current.comments = "\n".join(filter(None, [current.comments, comments]))
	if approved:
		doc.status = "Completed"
		doc.actual_end = actual_date or today()
		doc.flags.from_approval = True
	else:
		doc.status = "Rejected"
	doc.flags.ignore_permissions = True
	doc.save()
	log(doc.tna_plan, "Approval", doc, to_status=doc.status, remarks=comments)
	from tna_management import notifications

	notifications.approval_decided(doc, approved, comments)
	return doc.status


def run_custom_handler(doc):
	"""Ask a registered handler for the activity's state. A handler takes the
	activity doc and returns None or a dict with any of status, actual_start,
	actual_end, progress, remarks."""
	if doc.completion_mode != "Custom Handler" or doc.status in DONE_STATES:
		return False
	path = frappe.get_cached_value("TNA Activity", doc.activity, "custom_handler")
	if not path or path not in (frappe.get_hooks("tna_completion_handlers") or []):
		return False
	result = frappe.get_attr(path)(doc)
	if not result:
		return False
	doc.update(
		{
			k: v
			for k, v in result.items()
			if k in ("status", "actual_start", "actual_end", "progress", "remarks")
		}
	)
	doc.flags.from_linking = True
	doc.flags.from_plan_action = True
	doc.flags.ignore_permissions = True
	doc.save()
	return True


@frappe.whitelist()
def check_custom_handler(name):
	doc = _get(name)
	return run_custom_handler(doc)


def run_all_custom_handlers():
	for name in frappe.get_all(
		"TNA Plan Activity",
		filters={
			"completion_mode": "Custom Handler",
			"status": ["not in", DONE_STATES],
			"plan_status": ["in", ("Planned", "In Progress")],
		},
		pluck="name",
	):
		try:
			run_custom_handler(frappe.get_doc("TNA Plan Activity", name))
			frappe.db.commit()
		except Exception:
			frappe.db.rollback()
			frappe.log_error(title=_("TNA Management: custom handler failed for {0}").format(name))


@frappe.whitelist()
def get_events(start, end, filters=None):
	"""Calendar / Gantt events, coloured by health. Respects permissions."""
	settings = get_settings()
	colors = {
		"On Track": settings.color_on_track,
		"At Risk": settings.color_at_risk,
		"Delayed": settings.color_delayed,
		"Completed On Time": settings.color_on_track,
		"Completed Late": settings.color_at_risk,
	}
	conditions = [["planned_start", "<=", end], ["planned_end", ">=", start], ["status", "!=", "Cancelled"]]
	conditions += frappe.parse_json(filters) if filters else []
	rows = frappe.get_list(
		"TNA Plan Activity",
		filters=conditions,
		fields=[
			"name",
			"activity",
			"tna_plan",
			"planned_start",
			"planned_end",
			"progress",
			"health",
			"status",
		],
		limit_page_length=0,
	)
	for r in rows:
		r.activity = f"{r.activity} · {r.tna_plan}"
		r.allDay = 1
		r.color = colors.get(r.health) or settings.color_pending
	return rows
