# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, getdate, today

from tna_management.scheduling.engine import Calendar, SchedulingError, lead_time, schedule, topological_order
from tna_management.scheduling.planner import engine_rows, get_calendar

SCHEDULING_FIELDS = ("activity", "duration", "predecessors", "offset_days", "duration_basis", "qty_per_day")


class TNATemplate(Document):
	def validate(self):
		self.validate_rows()
		rows = engine_rows(self.activities)
		try:
			topological_order(rows)
			self.lead_time = lead_time(
				rows, Calendar(count_start_day=bool(frappe.get_cached_doc("TNA Settings").count_start_day))
			)
		except SchedulingError as e:
			frappe.throw(str(e), title=_("Scheduling Error"))
		self.activity_count = len(self.activities)
		self.bump_version()
		if self.is_default:
			self.clear_other_defaults()

	def validate_rows(self):
		seqs, acts = set(), set()
		for row in self.activities:
			if not row.sequence:
				row.sequence = row.idx
			if row.sequence in seqs:
				frappe.throw(_("Row {0}: sequence {1} is used twice.").format(row.idx, row.sequence))
			if row.activity in acts:
				frappe.throw(
					_("Row {0}: {1} appears twice. Each activity can be used once per template.").format(
						row.idx, row.activity
					)
				)
			seqs.add(row.sequence)
			acts.add(row.activity)
			if cint(row.duration) < 0:
				frappe.throw(_("Row {0}: duration cannot be negative.").format(row.idx))
			if row.duration_basis == "Per Quantity" and not row.qty_per_day:
				frappe.throw(_("Row {0}: set Quantity Per Day for a per-quantity duration.").format(row.idx))
			if frappe.get_cached_value("TNA Activity", row.activity, "disabled"):
				frappe.throw(_("Row {0}: activity {1} is disabled.").format(row.idx, row.activity))

	def bump_version(self):
		if self.is_new():
			return
		before = self.get_doc_before_save()
		if not before:
			return

		def sig(doc):
			return [tuple(r.get(f) for f in ("sequence", *SCHEDULING_FIELDS)) for r in doc.activities]

		if sig(before) != sig(self) and frappe.db.exists("TNA Plan", {"tna_template": self.name}):
			self.version = cint(before.version) + 1

	def clear_other_defaults(self):
		filters = {"is_default": 1, "name": ["!=", self.name]}
		if self.company:
			filters["company"] = ["in", [self.company, "", None]]
		for name in frappe.get_all("TNA Template", filters=filters, pluck="name"):
			frappe.db.set_value("TNA Template", name, "is_default", 0)


@frappe.whitelist()
def preview(template, direction=None, start_date=None, target_date=None, qty=None, company=None):
	"""Schedule a template without saving, for the Preview button."""
	doc = frappe.get_doc("TNA Template", template)
	doc.check_permission("read")
	settings = frappe.get_cached_doc("TNA Settings")
	direction = direction or doc.scheduling_direction or settings.scheduling_direction
	cal = get_calendar(doc.day_mode, doc.holiday_list, company or settings.default_company, warn=False)
	rows = engine_rows(doc.activities, qty)
	try:
		if direction == "Backward":
			if not target_date:
				frappe.throw(_("Enter a target date for a backward schedule."))
			result = schedule(
				rows,
				cal,
				"Backward",
				target_date=getdate(target_date),
				buffer_days=doc.buffer_days or settings.buffer_days,
			)
		else:
			result = schedule(rows, cal, "Forward", start_date=getdate(start_date or today()))
	except SchedulingError as e:
		frappe.throw(str(e))
	by_seq = {cint(r.sequence): r for r in doc.activities}
	return {
		"start": result.start,
		"end": result.end,
		"rows": [
			{
				"sequence": seq,
				"activity": by_seq[seq].activity,
				"start": slot.start,
				"end": slot.end,
				"float": slot.total_float,
				"critical": slot.critical,
				"duration": next(r["duration"] for r in rows if r["seq"] == seq),
			}
			for seq, slot in sorted(result.slots.items(), key=lambda kv: (kv[1].start, kv[0]))
		],
	}
