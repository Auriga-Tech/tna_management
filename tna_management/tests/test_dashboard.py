# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from tna_management.tna_management.page.tna_dashboard.tna_dashboard import _cell, classify, get_data


class TestTNADashboard(IntegrationTestCase):
	def row(self, status="Not Started", end=0, actual=None, plan_status="In Progress", health="On Track"):
		today_ = getdate(today())
		a = frappe._dict(
			status=status,
			health=health,
			planned_end=add_days(today_, end),
			actual_end=add_days(today_, actual) if actual is not None else None,
		)
		return classify(a, plan_status, today_, getdate(add_days(today_, 7)))

	def test_overdue_and_due_soon(self):
		late = self.row(end=-3)
		self.assertEqual((late.overdue, late.overdue_days, late.bucket), (True, 3, "Delayed"))
		self.assertTrue(self.row(end=0).due_soon)
		self.assertTrue(self.row(end=7).due_soon)
		self.assertFalse(self.row(end=8).due_soon)
		self.assertFalse(self.row(end=-3, plan_status="On Hold").overdue)

	def test_on_time(self):
		self.assertIs(self.row(status="Completed", end=-2, actual=-2).on_time, True)
		self.assertIs(self.row(status="Completed", end=-2, actual=-1).on_time, False)
		self.assertIsNone(self.row(end=2).on_time)

	def test_data_shape_and_formula_guard(self):
		data = get_data({"scope": "All Activated"})
		self.assertLessEqual({a.tna_plan for a in data["activities"]}, {p.name for p in data["plans"]})
		self.assertEqual(_cell("=1+1"), "'=1+1")
