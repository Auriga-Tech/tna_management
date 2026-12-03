# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt

from datetime import date, timedelta

from frappe.tests import UnitTestCase

from tna_management.scheduling.engine import (
	Calendar,
	Link,
	SchedulingError,
	fit_to_target,
	forecast,
	format_predecessors,
	lead_time,
	parse_predecessors,
	schedule,
	topological_order,
)


def acts():
	return [
		{"seq": 1, "duration": 3},
		{"seq": 2, "duration": 2, "preds": parse_predecessors("1")},
		{"seq": 3, "duration": 4, "preds": parse_predecessors("1SS+1")},
		{"seq": 4, "duration": 1, "preds": parse_predecessors("2, 3")},
	]


def sundays(year=2026):
	d = date(year, 1, 1)
	return [d + timedelta(days=i) for i in range(400) if (d + timedelta(days=i)).weekday() == 6]


class TestEngine(UnitTestCase):
	def test_parse(self):
		links = parse_predecessors("2, 3SS+1, 4ff-2")
		self.assertEqual(links, [Link(2, "FS", 0), Link(3, "SS", 1), Link(4, "FF", -2)])
		self.assertEqual(format_predecessors(links), "2, 3SS+1, 4FF-2")
		with self.assertRaises(SchedulingError):
			parse_predecessors("two")

	def test_forward(self):
		result = schedule(acts(), Calendar(), "Forward", start_date=date(2026, 1, 1))
		self.assertEqual(result.slots[1].end, date(2026, 1, 3))
		self.assertEqual(result.slots[2].start, date(2026, 1, 4))
		self.assertEqual(result.slots[3].start, date(2026, 1, 2))
		self.assertEqual(result.end, date(2026, 1, 6))
		self.assertEqual(lead_time(acts()), 6)

	def test_float_and_critical_path(self):
		rows = [
			{"seq": 1, "duration": 2},
			{"seq": 2, "duration": 5, "preds": [Link(1)]},
			{"seq": 3, "duration": 1, "preds": [Link(1)]},
			{"seq": 4, "duration": 1, "preds": [Link(2), Link(3)]},
		]
		result = schedule(rows, Calendar(), "Forward", start_date=date(2026, 1, 1))
		self.assertTrue(result.slots[2].critical)
		self.assertFalse(result.slots[3].critical)
		self.assertEqual(result.slots[3].total_float, 4)

	def test_backward_skips_holidays(self):
		cal = Calendar(sundays())
		result = schedule(acts(), cal, "Backward", target_date=date(2026, 2, 1), buffer_days=1)
		self.assertEqual(result.end, date(2026, 1, 31))
		for slot in result.slots.values():
			self.assertNotEqual(slot.start.weekday(), 6)
			self.assertNotEqual(slot.end.weekday(), 6)

	def test_loop_detected(self):
		with self.assertRaises(SchedulingError):
			topological_order([{"seq": 1, "preds": [Link(2)]}, {"seq": 2, "preds": [Link(1)]}])

	def test_compress(self):
		_rows, result, ok = fit_to_target(acts(), Calendar(), date(2026, 1, 1), date(2026, 1, 5))
		self.assertTrue(ok)
		self.assertLessEqual(result.end, date(2026, 1, 5))

	def test_forecast_pushes_successors(self):
		rows = acts()
		rows[0].update(state="done", actual_start=date(2026, 1, 1), actual_end=date(2026, 1, 6))
		rows[1].update(state="open", planned_start=date(2026, 1, 4))
		rows[2].update(state="void")
		rows[3].update(state="open")
		fc = forecast(rows, Calendar(), date(2026, 1, 3), date(2026, 1, 1))
		self.assertEqual(fc[2].start, date(2026, 1, 7))
		self.assertEqual(fc[4].start, date(2026, 1, 9))
		self.assertNotIn(3, fc)
