# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt
"""Scheduling engine for TNA plans.

Pure Python with no Frappe imports, so it can be unit-tested on its own.

An activity is a dict with:
    seq           unique sequence number inside the plan/template
    duration      days (0 = milestone)
    preds         list of Link (predecessor seq, type FS/SS/FF/SF, lag days)
    offset        days after the plan start, used as a floor (mainly for activities without predecessors)
    compressible  whether `fit_to_target` may shorten it
    min_duration  floor when compressing

All day arithmetic goes through a Calendar, so "days" are working days when the
calendar has holidays and plain calendar days when it has none.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

LINK_TYPES = ("FS", "SS", "FF", "SF")
_TOKEN = re.compile(r"^(\d+)\s*(FS|SS|FF|SF)?\s*(?:([+-])\s*(\d+))?$", re.IGNORECASE)


class SchedulingError(ValueError):
	pass


@dataclass(frozen=True)
class Link:
	seq: int
	type: str = "FS"
	lag: int = 0


def parse_predecessors(text: str | None) -> list[Link]:
	"""Parse "2, 3SS+1, 4FF-2" into Links. Raise SchedulingError on a bad token."""
	links = []
	for raw in re.split(r"[,;]", text or ""):
		token = raw.strip()
		if not token:
			continue
		m = _TOKEN.match(token.replace(" ", ""))
		if not m:
			raise SchedulingError(f"Cannot read predecessor '{token}'. Use e.g. 2, 3SS+1 or 4FF-2.")
		seq, typ, sign, lag = m.groups()
		lag_days = int(lag or 0) * (-1 if sign == "-" else 1)
		links.append(Link(int(seq), (typ or "FS").upper(), lag_days))
	return links


def format_predecessors(links: list[Link]) -> str:
	out = []
	for link in links:
		text = str(link.seq)
		if link.type != "FS" or link.lag:
			text += link.type
		if link.lag:
			text += f"{link.lag:+d}"
		out.append(text)
	return ", ".join(out)


class Calendar:
	"""Working-day arithmetic. With no holidays every day is a working day."""

	def __init__(self, holidays=(), count_start_day: bool = True):
		self.holidays = frozenset(holidays)
		self.count_start_day = count_start_day

	def is_working(self, d: date) -> bool:
		return d not in self.holidays

	def next_working(self, d: date) -> date:
		guard = 0
		while not self.is_working(d):
			d += timedelta(days=1)
			guard += 1
			if guard > 3660:
				raise SchedulingError("The holiday list leaves no working days.")
		return d

	def prev_working(self, d: date) -> date:
		guard = 0
		while not self.is_working(d):
			d -= timedelta(days=1)
			guard += 1
			if guard > 3660:
				raise SchedulingError("The holiday list leaves no working days.")
		return d

	def add(self, d: date, n: int) -> date:
		"""Move n working days from d (n may be negative). 0 snaps forward to a working day."""
		if not self.holidays:
			return d + timedelta(days=n)
		if n == 0:
			return self.next_working(d)
		step = 1 if n > 0 else -1
		remaining = abs(n)
		while remaining:
			d += timedelta(days=step)
			if self.is_working(d):
				remaining -= 1
		return d

	def diff(self, a: date, b: date) -> int:
		"""Signed number of working days to move from a to reach b."""
		if not self.holidays:
			return (b - a).days
		if a == b:
			return 0
		step = 1 if b > a else -1
		count = 0
		d = a
		while d != b:
			d += timedelta(days=step)
			if self.is_working(d):
				count += step
		return count

	# duration conventions -------------------------------------------------
	@property
	def gap(self) -> int:
		"""Days between a predecessor's finish and a finish-to-start successor's start."""
		return 1 if self.count_start_day else 0

	def finish(self, start: date, duration: int) -> date:
		return self.add(start, max(duration - self.gap, 0))

	def start_for(self, finish: date, duration: int) -> date:
		return self.add(finish, -max(duration - self.gap, 0))


@dataclass
class Slot:
	seq: int
	start: date
	end: date
	late_start: date | None = None
	late_end: date | None = None
	total_float: int = 0
	critical: bool = False


@dataclass
class Schedule:
	start: date
	end: date
	slots: dict[int, Slot] = field(default_factory=dict)

	@property
	def span(self) -> int:
		return (self.end - self.start).days + 1


def _index(activities):
	by_seq = {}
	for a in activities:
		seq = int(a["seq"])
		if seq in by_seq:
			raise SchedulingError(f"Sequence {seq} is used twice.")
		by_seq[seq] = a
	for a in activities:
		for link in a.get("preds") or []:
			if link.seq not in by_seq:
				raise SchedulingError(f"Activity {a['seq']} depends on {link.seq}, which does not exist.")
			if link.seq == int(a["seq"]):
				raise SchedulingError(f"Activity {a['seq']} cannot depend on itself.")
			if link.type not in LINK_TYPES:
				raise SchedulingError(f"Unknown dependency type {link.type}.")
	return by_seq


def topological_order(activities) -> list[int]:
	"""Sequence numbers ordered so every predecessor comes first. Raise on a cycle."""
	by_seq = _index(activities)
	indegree = {seq: 0 for seq in by_seq}
	successors = {seq: [] for seq in by_seq}
	for seq, a in by_seq.items():
		for link in a.get("preds") or []:
			indegree[seq] += 1
			successors[link.seq].append(seq)
	ready = sorted(seq for seq, n in indegree.items() if n == 0)
	order = []
	while ready:
		seq = ready.pop(0)
		order.append(seq)
		for nxt in successors[seq]:
			indegree[nxt] -= 1
			if indegree[nxt] == 0:
				ready.append(nxt)
				ready.sort()
	if len(order) != len(by_seq):
		stuck = sorted(seq for seq, n in indegree.items() if n > 0)
		raise SchedulingError(f"The dependencies form a loop between activities {', '.join(map(str, stuck))}.")
	return order


def _constraint_start(link: Link, pred: Slot, duration: int, cal: Calendar) -> date:
	if link.type == "FS":
		return cal.add(pred.end, cal.gap + link.lag)
	if link.type == "SS":
		return cal.add(pred.start, link.lag)
	if link.type == "FF":
		return cal.start_for(cal.add(pred.end, link.lag), duration)
	# SF
	return cal.start_for(cal.add(pred.start, link.lag), duration)


def forward_pass(activities, base: date, cal: Calendar, floors: dict | None = None, fixed: dict | None = None):
	"""Earliest dates for every activity.

	floors: {seq: date} earliest allowed start (e.g. today, or the current planned start)
	fixed:  {seq: (start, end)} activities whose dates are already known (actuals)
	"""
	by_seq = _index(activities)
	base = cal.next_working(base)
	floors = floors or {}
	fixed = fixed or {}
	slots: dict[int, Slot] = {}
	for seq in topological_order(activities):
		a = by_seq[seq]
		duration = max(int(a.get("duration") or 0), 0)
		if seq in fixed:
			start, end = fixed[seq]
			slots[seq] = Slot(seq, start, end)
			continue
		start = cal.add(base, int(a.get("offset") or 0))
		for link in a.get("preds") or []:
			pred = slots.get(link.seq)
			if pred is None:  # skipped/removed predecessor
				continue
			start = max(start, _constraint_start(link, pred, duration, cal))
		if seq in floors and floors[seq]:
			start = max(start, floors[seq])
		start = cal.next_working(start)
		slots[seq] = Slot(seq, start, cal.finish(start, duration))
	return slots


def backward_pass(activities, slots: dict[int, Slot], project_end: date, cal: Calendar):
	"""Fill late dates, float and the critical flag on slots (in place)."""
	by_seq = _index(activities)
	successors: dict[int, list[tuple[int, Link]]] = {seq: [] for seq in by_seq}
	for seq, a in by_seq.items():
		for link in a.get("preds") or []:
			successors[link.seq].append((seq, link))
	for seq in reversed(topological_order(activities)):
		a = by_seq[seq]
		duration = max(int(a.get("duration") or 0), 0)
		late_end = project_end
		for succ_seq, link in successors[seq]:
			succ = slots[succ_seq]
			if link.type == "FS":
				candidate = cal.add(succ.late_start, -(cal.gap + link.lag))
			elif link.type == "SS":
				candidate = cal.finish(cal.add(succ.late_start, -link.lag), duration)
			elif link.type == "FF":
				candidate = cal.add(succ.late_end, -link.lag)
			else:  # SF
				candidate = cal.finish(cal.add(succ.late_end, -link.lag), duration)
			late_end = min(late_end, candidate)
		late_end = cal.prev_working(late_end)
		slot = slots[seq]
		slot.late_end = late_end
		slot.late_start = cal.start_for(late_end, duration)
		slot.total_float = cal.diff(slot.start, slot.late_start)
		slot.critical = slot.total_float <= 0


def schedule(
	activities,
	cal: Calendar,
	direction: str = "Forward",
	start_date: date | None = None,
	target_date: date | None = None,
	buffer_days: int = 0,
) -> Schedule:
	"""Schedule activities forward from start_date, or backward so the plan ends on
	target_date minus buffer_days (working days)."""
	if not activities:
		anchor = start_date or target_date or date.today()
		return Schedule(anchor, anchor, {})

	if direction == "Backward":
		if not target_date:
			raise SchedulingError("A backward plan needs a target date.")
		finish_by = cal.prev_working(cal.add(target_date, -int(buffer_days or 0)))
		base = finish_by
		slots = {}
		for _ in range(6):
			slots = forward_pass(activities, base, cal)
			end = max(s.end for s in slots.values())
			shift = cal.diff(end, finish_by)
			if shift == 0:
				break
			base = cal.add(cal.next_working(base), shift)
	else:
		if not start_date:
			raise SchedulingError("A forward plan needs a start date.")
		slots = forward_pass(activities, start_date, cal)

	start = min(s.start for s in slots.values())
	end = max(s.end for s in slots.values())
	backward_pass(activities, slots, end, cal)
	return Schedule(start, end, slots)


def lead_time(activities, cal: Calendar | None = None) -> int:
	"""Length of the critical path in days (calendar days on an empty calendar)."""
	if not activities:
		return 0
	cal = cal or Calendar()
	result = schedule(activities, cal, "Forward", start_date=date(2001, 1, 1))
	return cal.diff(result.start, result.end) + cal.gap


def fit_to_target(activities, cal: Calendar, start_date: date, target_date: date, buffer_days: int = 0):
	"""Shorten compressible activities proportionally so a forward plan ends by the target.

	Returns (activities_with_new_durations, schedule, fitted). Durations never fall
	below min_duration (default 1; 0 for milestones)."""
	finish_by = cal.prev_working(cal.add(target_date, -int(buffer_days or 0)))
	current = [dict(a) for a in activities]
	result = schedule(current, cal, "Forward", start_date=start_date)
	if result.end <= finish_by:
		return current, result, True

	available = max(cal.diff(cal.next_working(start_date), finish_by) + cal.gap, 1)
	needed = max(cal.diff(result.start, result.end) + cal.gap, 1)
	factor = available / needed
	for _ in range(25):
		changed = False
		for a in current:
			if not a.get("compressible", True):
				continue
			original = next(x for x in activities if x["seq"] == a["seq"])
			floor = int(a.get("min_duration") or (0 if not original.get("duration") else 1))
			new = max(floor, math.floor(int(original.get("duration") or 0) * factor))
			if new != a.get("duration"):
				a["duration"] = new
				changed = True
		result = schedule(current, cal, "Forward", start_date=start_date)
		if result.end <= finish_by:
			return current, result, True
		if not changed and factor <= 0:
			break
		factor *= 0.9
		if factor < 0.01:
			break
	return current, result, False


def forecast(activities, cal: Calendar, today: date, base: date):
	"""Forecast dates from progress.

	Each activity dict may also carry:
	    state         "done", "running", "open" or "void" (skipped/cancelled)
	    actual_start, actual_end, planned_start, planned_end
	Done activities keep their actual dates; running ones end no earlier than today;
	open ones start no earlier than today or their planned start. Void activities
	are dropped and do not hold up their successors.
	"""
	live = []
	void = {int(a["seq"]) for a in activities if a.get("state") == "void"}
	for a in activities:
		if int(a["seq"]) in void:
			continue
		b = dict(a)
		b["preds"] = [link for link in a.get("preds") or [] if link.seq not in void]
		live.append(b)

	fixed, floors = {}, {}
	for a in live:
		seq = int(a["seq"])
		duration = max(int(a.get("duration") or 0), 0)
		state = a.get("state")
		if state == "done":
			end = a.get("actual_end") or a.get("planned_end") or today
			start = a.get("actual_start") or end
			fixed[seq] = (start, end)
		elif state == "running":
			start = a.get("actual_start") or a.get("planned_start") or today
			end = max(cal.finish(start, duration), cal.next_working(today))
			fixed[seq] = (start, end)
		else:
			floors[seq] = max(d for d in (cal.next_working(today), a.get("planned_start")) if d)
	return forward_pass(live, base, cal, floors=floors, fixed=fixed)
