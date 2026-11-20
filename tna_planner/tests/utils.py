# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt

import frappe
from frappe.utils import add_days, getdate, today


def before_tests():
	"""On a fresh CI site, finish the ERPNext setup wizard so a company exists."""
	frappe.clear_cache()
	if frappe.db.a_row_exists("Company"):
		return
	from frappe.desk.page.setup_wizard.setup_wizard import setup_complete

	year = getdate().year
	setup_complete(
		{
			"currency": "INR",
			"full_name": "Test User",
			"company_name": "TNA Test Company",
			"timezone": "Asia/Kolkata",
			"company_abbr": "TTC",
			"industry": "Manufacturing",
			"country": "India",
			"fy_start_date": f"{year}-01-01",
			"fy_end_date": f"{year}-12-31",
			"language": "english",
			"company_tagline": "Testing",
			"email": "test@example.com",
			"password": "test",
			"chart_of_accounts": "Standard",
		}
	)
	frappe.db.commit()


def company():
	return frappe.db.get_value("Company", {}, "name", order_by="creation asc")


def ensure(doctype, name, values):
	if not frappe.db.exists(doctype, name):
		frappe.get_doc({"doctype": doctype, **values}).insert(ignore_permissions=True)
	return name


def make_item(code, group, is_stock=1):
	ensure("Item Group", group, {"item_group_name": group, "parent_item_group": "All Item Groups"})
	return ensure(
		"Item",
		code,
		{
			"item_code": code,
			"item_name": code,
			"item_group": group,
			"stock_uom": "Nos",
			"is_stock_item": is_stock,
		},
	)


def warehouse(company_name):
	return frappe.db.get_value("Warehouse", {"company": company_name, "is_group": 0}, "name")


def make_sales_order(item_code, qty=1000, days=90, lines=1):
	comp = company()
	ensure(
		"Customer", "_TNA Test Customer", {"customer_name": "_TNA Test Customer", "customer_type": "Company"}
	)
	so = frappe.get_doc(
		{
			"doctype": "Sales Order",
			"company": comp,
			"customer": "_TNA Test Customer",
			"transaction_date": today(),
			"delivery_date": add_days(today(), days),
			"po_no": f"PO-{frappe.generate_hash(length=6)}",
			"items": [
				{
					"item_code": item_code,
					"qty": qty,
					"rate": 100,
					"delivery_date": add_days(today(), days),
					"warehouse": warehouse(comp),
				}
				for _ in range(lines)
			],
		}
	)
	so.insert(ignore_permissions=True)
	so.submit()
	return so


def make_purchase_order(item_code, so, qty=500, submit=True):
	comp = company()
	ensure("Supplier", "_TNA Test Supplier", {"supplier_name": "_TNA Test Supplier"})
	po = frappe.get_doc(
		{
			"doctype": "Purchase Order",
			"company": comp,
			"supplier": "_TNA Test Supplier",
			"transaction_date": today(),
			"schedule_date": add_days(today(), 10),
			"items": [
				{
					"item_code": item_code,
					"qty": qty,
					"rate": 10,
					"schedule_date": add_days(today(), 10),
					"warehouse": warehouse(comp),
					"sales_order": so.name,
					"sales_order_item": so.items[0].name,
				}
			],
		}
	)
	po.insert(ignore_permissions=True)
	if submit:
		po.submit()
	return po
