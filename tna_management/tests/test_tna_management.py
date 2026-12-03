# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt
"""End-to-end: preset → Sales Order → plans → activation → progress from
transactions → approvals → change control."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from tna_management import plan_service
from tna_management.integrations import reference
from tna_management.setup.presets import load
from tna_management.tests.utils import make_item, make_purchase_order, make_sales_order
from tna_management.tna_management.doctype.tna_plan_activity.tna_plan_activity import (
	decide_approval,
	send_for_approval,
	set_status,
)

TEMPLATE = "Apparel - New Style (90 Days)"
PLANNER = "tna.planner@example.com"


def activity(plan, name):
	return frappe.get_doc("TNA Plan Activity", {"tna_plan": plan, "activity": name})


class TestTNAManagement(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		load("apparel")
		settings = frappe.get_single("TNA Settings")
		settings.day_mode = "Calendar Days"
		settings.enable_notifications = 0
		settings.missing_owner_policy = "Assign Plan Owner"
		settings.overflow_policy = "Warn"
		settings.past_start_policy = "Warn"
		settings.successor_shift = "Suggest"
		settings.predecessor_enforcement = "Warn"
		settings.delay_reason_mandatory = 1
		settings.save()
		make_item("_TNA Garment", "_TNA Garments")
		make_item("_TNA Fabric", "_TNA Fabric")
		make_item("_TNA Button", "_TNA Trims")
		if not frappe.db.exists("User", PLANNER):
			user = frappe.get_doc(
				{"doctype": "User", "email": PLANNER, "first_name": "TNA Management", "send_welcome_email": 0}
			)
			user.append("roles", {"role": "TNA Planner"})
			user.insert(ignore_permissions=True)

	def new_plans(self, qty=1000, days=90, lines=1):
		so = make_sales_order("_TNA Garment", qty=qty, days=days, lines=lines)
		data = reference.get_plan_lines("Sales Order", so.name)
		lines = [{"key": l["key"], "tna_template": TEMPLATE} for l in data["lines"]]
		result = reference.create_plans("Sales Order", so.name, lines, activate=1)
		return so, result["created"]

	def test_create_from_sales_order(self):
		so, created = self.new_plans(lines=2)
		self.assertEqual(len(created), 2)
		plan = frappe.get_doc("TNA Plan", created[0])
		self.assertEqual(plan.status, "Planned")
		self.assertEqual(plan.party, "_TNA Test Customer")
		self.assertTrue(plan.baseline_locked)
		self.assertEqual(getdate(plan.target_date), getdate(so.delivery_date))
		# backward from delivery minus buffer: nothing ends after the target
		self.assertLessEqual(getdate(plan.planned_end_date), getdate(plan.target_date))
		acts = frappe.get_all(
			"TNA Plan Activity",
			filters={"tna_plan": plan.name},
			fields=["planned_end", "baseline_end", "owner_user"],
		)
		self.assertEqual(len(acts), 20)
		self.assertTrue(all(a.baseline_end == a.planned_end for a in acts))
		self.assertTrue(all(a.owner_user == "Administrator" for a in acts))
		# a second run does not duplicate
		again = reference.create_plans(
			"Sales Order", so.name, [{"key": l.name, "tna_template": TEMPLATE} for l in so.items], activate=0
		)
		self.assertEqual(again["created"], [])
		self.assertEqual(len(again["skipped"]), 2)

	def test_purchase_order_completes_matching_activity(self):
		so, (plan,) = self.new_plans()
		po = make_purchase_order("_TNA Fabric", so)
		fabric_po = activity(plan, "Fabric Purchase Order")
		trims_po = activity(plan, "Trims Purchase Order")
		self.assertEqual(fabric_po.status, "Completed")
		self.assertEqual(getdate(fabric_po.actual_end), getdate(po.transaction_date))
		self.assertEqual(fabric_po.linked_documents[0].linked_name, po.name)
		self.assertEqual(trims_po.status, "Not Started")  # match condition keeps fabric out of trims
		self.assertEqual(frappe.db.get_value("TNA Plan", plan, "status"), "In Progress")

		po.cancel()
		fabric_po.reload()
		self.assertEqual(fabric_po.status, "Not Started")
		self.assertFalse(fabric_po.linked_documents)

	def test_draft_document_starts_activity(self):
		so, (plan,) = self.new_plans()
		make_purchase_order("_TNA Button", so, submit=False)
		self.assertEqual(activity(plan, "Trims Purchase Order").status, "In Progress")

	def test_approval_rounds(self):
		_so, (plan,) = self.new_plans()
		name = activity(plan, "Lab Dip Approval").name
		frappe.set_user(PLANNER)
		try:
			with self.assertRaises(frappe.ValidationError):
				set_status(name, "Completed")  # approvals complete only through approval
		finally:
			frappe.set_user("Administrator")
		send_for_approval(name)
		decide_approval(name, 0, "Shade too dark")
		act = frappe.get_doc("TNA Plan Activity", name)
		self.assertEqual(act.status, "Rejected")
		send_for_approval(name)
		decide_approval(name, 1, "OK")
		act.reload()
		self.assertEqual(act.status, "Completed")
		self.assertEqual(act.approval_round, 2)
		self.assertEqual([r.result for r in act.approval_rounds], ["Rejected", "Approved"])

	def test_checklist_and_skip_rules(self):
		_so, (plan,) = self.new_plans()
		tech = activity(plan, "Tech Pack Review")
		with self.assertRaises(frappe.ValidationError):
			set_status(tech.name, "Completed")
		for row in tech.checklist:
			row.checked = 1
		tech.save()
		set_status(tech.name, "Completed")
		self.assertEqual(activity(plan, "Tech Pack Review").status, "Completed")

		with self.assertRaises(frappe.ValidationError):
			set_status(activity(plan, "Cutting").name, "Skipped", remarks="n/a")  # mandatory
		docs = activity(plan, "Shipping Documents")
		set_status(docs.name, "Skipped", remarks="Customer handles documents")
		self.assertEqual(activity(plan, "Shipping Documents").status, "Skipped")

	def test_late_completion_needs_delay_reason(self):
		_so, (plan,) = self.new_plans()
		act = activity(plan, "Order Confirmation")
		frappe.db.set_value(
			"TNA Plan Activity",
			act.name,
			{"planned_start": add_days(today(), -5), "planned_end": add_days(today(), -3)},
		)
		with self.assertRaises(frappe.ValidationError):
			set_status(act.name, "Completed")
		set_status(act.name, "Completed", delay_reason="Late order confirmation")
		act.reload()
		self.assertEqual(act.health, "Completed Late")

	def test_cancel_guard_and_cancel_plans(self):
		so, created = self.new_plans()
		with self.assertRaises(frappe.ValidationError):
			so.cancel()
		reference.cancel_plans("Sales Order", so.name, "Order cancelled")
		so.reload()
		so.cancel()
		self.assertEqual(frappe.db.get_value("TNA Plan", created[0], "status"), "Cancelled")

	def test_target_date_change_replans(self):
		_so, (plan,) = self.new_plans()
		before = getdate(frappe.db.get_value("TNA Plan", plan, "planned_end_date"))
		plan_service.set_target_date(plan, add_days(today(), 120), "Customer extended", mode="Auto Re-plan")
		doc = frappe.get_doc("TNA Plan", plan)
		self.assertGreater(getdate(doc.planned_end_date), before)
		self.assertEqual(doc.revision_no, 1)
		self.assertTrue(
			frappe.db.exists("TNA Plan Revision", {"tna_plan": plan, "revision_type": "Target Date Change"})
		)
		# baseline stays where it was
		self.assertEqual(getdate(doc.baseline_end_date), before)

	def test_change_template_keeps_progress(self):
		so, (plan,) = self.new_plans()
		make_purchase_order("_TNA Fabric", so)
		plan_service.change_template(plan, "Apparel - Repeat Order (45 Days)", "Repeat style")
		names = frappe.get_all(
			"TNA Plan Activity", filters={"tna_plan": plan, "status": ["!=", "Cancelled"]}, pluck="activity"
		)
		self.assertNotIn("Lab Dip Approval", names)
		self.assertEqual(activity(plan, "Fabric Purchase Order").status, "Completed")
		self.assertEqual(
			frappe.db.get_value("TNA Plan", plan, "tna_template"), "Apparel - Repeat Order (45 Days)"
		)

	def test_forecast_flags_replan(self):
		_so, (plan,) = self.new_plans()
		first = activity(plan, "Order Confirmation")
		# first activity runs long: it was due yesterday and is still open
		frappe.db.set_value(
			"TNA Plan Activity",
			first.name,
			{"planned_start": add_days(today(), -4), "planned_end": add_days(today(), -1)},
		)
		set_status(first.name, "In Progress", actual_date=add_days(today(), -4))
		plan_service.refresh_plan(plan)
		self.assertEqual(activity(plan, "Order Confirmation").health, "Delayed")
		self.assertIn(frappe.db.get_value("TNA Plan", plan, "health"), ("At Risk", "Delayed"))

	def test_manual_plan_forward(self):
		plan = frappe.get_doc(
			{
				"doctype": "TNA Plan",
				"tna_template": "Apparel - Repeat Order (45 Days)",
				"scheduling_direction": "Forward",
				"start_date": today(),
				"item_code": "_TNA Garment",
				"qty": 2000,
			}
		).insert()
		self.assertEqual(plan.status, "Draft")
		self.assertEqual(frappe.db.count("TNA Plan Activity", {"tna_plan": plan.name}), 12)
		self.assertEqual(getdate(frappe.db.get_value("TNA Plan", plan.name, "start_date")), getdate(today()))
		# per-quantity duration: 2000 pcs at 800/day sewing = 3 days, raised to the minimum of 4
		self.assertEqual(activity(plan.name, "Sewing").duration, 4)
		with self.assertRaises(frappe.ValidationError):
			set_status(activity(plan.name, "Order Confirmation").name, "In Progress")  # draft plan
		plan_service.activate_plan(plan.name)
		self.assertEqual(frappe.db.get_value("TNA Plan", plan.name, "status"), "Planned")

	def test_reports_run(self):
		self.new_plans()
		from frappe.desk.query_report import run

		for report in (
			"TNA Matrix",
			"Delay Analysis",
			"Owner Performance",
			"Activity Lead Time",
			"Plans at Risk",
		):
			result = run(report, filters={})
			self.assertIn("result", result, report)
		matrix = run("TNA Matrix", filters={})
		self.assertTrue(any(c.get("fieldname", "").startswith("a_") for c in matrix["columns"]))
