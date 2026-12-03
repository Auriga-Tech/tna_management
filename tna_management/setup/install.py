# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt
"""Install defaults. Every step skips records that already exist, so an
administrator's changes survive reinstalls and upgrades."""

import frappe

ROLES = ("TNA Manager", "TNA Planner", "TNA Activity Owner", "TNA Viewer")

ACTIVITY_GROUPS = (
	("Order & Planning", 10, "#5e35b1"),
	("Design & Sampling", 20, "#8e24aa"),
	("Sourcing", 30, "#1e88e5"),
	("Material Receiving", 40, "#00897b"),
	("Pre-Production", 50, "#c0ca33"),
	("Production", 60, "#43a047"),
	("Quality", 70, "#fb8c00"),
	("Packing & Shipping", 80, "#6d4c41"),
	("Commercial", 90, "#546e7a"),
)

# Default groups renamed after 1.0.0: old name -> new name.
RENAMED_GROUPS = {
	"Order & Pre-production": "Order & Planning",
	"Packing & Logistics": "Packing & Shipping",
}

DELAY_REASONS = (
	("Customer approval pending", "Customer"),
	("Customer changed specification", "Customer"),
	("Late order confirmation", "Customer"),
	("Supplier delivery late", "Supplier"),
	("Supplier quality rejected", "Supplier"),
	("Raw material shortage", "Supplier"),
	("Capacity / line not available", "Internal"),
	("Machine breakdown", "Internal"),
	("Internal quality rejection", "Internal"),
	("Rework required", "Internal"),
	("Labour shortage", "Internal"),
	("Power / utility failure", "External"),
	("Transport / port delay", "External"),
	("Holiday / force majeure", "External"),
)

REFERENCE_DEFAULTS = [
	{
		"reference_doctype": "Sales Order",
		"enabled": 1,
		"granularity": "Line",
		"create_mode": "Manual",
		"items_field": "items",
		"item_field": "item_code",
		"qty_field": "qty",
		"uom_field": "uom",
		"start_date_field": "transaction_date",
		"target_date_field": "delivery_date",
		"party_type": "Customer",
		"party_field": "customer",
		"party_reference_field": "po_no",
		"on_cancel": "Block",
		"on_target_date_change": "Notify",
		"on_qty_change": "Update Quantity",
	}
]

LINKED_DEFAULTS = [
	# doctype, enabled, trigger, item_level, items_field, item_field, qty_field, date_field, match_by_item
	("Material Request", 1, "Submit", 1, "items", "item_code", "qty", "transaction_date", 0),
	("Purchase Order", 1, "Submit", 1, "items", "item_code", "qty", "transaction_date", 0),
	("Purchase Receipt", 1, "Submit", 1, "items", "item_code", "received_qty", "posting_date", 0),
	("BOM", 1, "Submit", 0, "items", "item", "quantity", "", 1),
	("Work Order", 1, "Submit", 0, "required_items", "production_item", "qty", "", 0),
	("Quality Inspection", 1, "Submit", 0, "readings", "item_code", "sample_size", "report_date", 0),
	("Delivery Note", 1, "Submit", 1, "items", "item_code", "qty", "posting_date", 0),
	("Sales Invoice", 1, "Submit", 1, "items", "item_code", "qty", "posting_date", 0),
	("Job Card", 0, "Submit", 0, "time_logs", "production_item", "total_completed_qty", "posting_date", 0),
	("Stock Entry", 0, "Submit", 1, "items", "item_code", "qty", "posting_date", 0),
	("Production Plan", 0, "Submit", 1, "po_items", "item_code", "planned_qty", "posting_date", 0),
	("Supplier Quotation", 0, "Submit", 1, "items", "item_code", "qty", "transaction_date", 0),
]


def after_install():
	create_roles()
	create_masters()
	create_settings()


def create_roles():
	for role in ROLES:
		if not frappe.db.exists("Role", role):
			frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": 1}).insert(
				ignore_permissions=True
			)
		else:
			frappe.db.set_value("Role", role, "desk_access", 1)


def create_masters():
	for name, seq, color in ACTIVITY_GROUPS:
		if not frappe.db.exists("TNA Activity Group", name):
			frappe.get_doc(
				{
					"doctype": "TNA Activity Group",
					"activity_group_name": name,
					"sequence": seq,
					"color": color,
				}
			).insert(ignore_permissions=True)
	for reason, category in DELAY_REASONS:
		if not frappe.db.exists("TNA Delay Reason", reason):
			frappe.get_doc({"doctype": "TNA Delay Reason", "reason": reason, "category": category}).insert(
				ignore_permissions=True
			)
	if not frappe.db.exists("TNA Template Category", "General"):
		frappe.get_doc({"doctype": "TNA Template Category", "category_name": "General"}).insert(
			ignore_permissions=True
		)


def create_settings():
	settings = frappe.get_single("TNA Settings")
	if settings.reference_doctypes or settings.linked_doctypes:
		return
	settings.enabled = 1
	settings.default_company = frappe.defaults.get_global_default("company")
	for row in REFERENCE_DEFAULTS:
		settings.append("reference_doctypes", row)
	for (
		dt,
		enabled,
		trigger,
		item_level,
		items_field,
		item_field,
		qty_field,
		date_field,
		match_by_item,
	) in LINKED_DEFAULTS:
		if not frappe.db.exists("DocType", dt):
			continue
		settings.append(
			"linked_doctypes",
			{
				"linked_doctype": dt,
				"enabled": enabled,
				"trigger_event": trigger,
				"item_level": item_level,
				"items_field": items_field,
				"item_field": item_field,
				"qty_field": qty_field,
				"date_field": date_field,
				"match_by_item": match_by_item,
				"auto_link": 1,
				"reverse_on_cancel": 1,
			},
		)
	settings.append("escalation_levels", {"after_days_overdue": 2, "notify": "Plan Owner"})
	settings.append("escalation_levels", {"after_days_overdue": 5, "notify": "Owner's Manager"})
	settings.flags.ignore_permissions = True
	settings.save()


def before_uninstall():
	from tna_management.setup import custom_fields

	custom_fields.remove_all()


def after_migrate():
	create_roles()
	if frappe.db.exists("DocType", "TNA Settings"):
		from tna_management.setup import custom_fields

		custom_fields.sync()
