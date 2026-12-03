# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt
"""Product photos on plans and activities, so people can tell products apart at a
glance. The Item's image (or its template's) is copied to `item_image` and kept
in step when the Item changes."""

import frappe

DOCTYPES = ("TNA Plan", "TNA Plan Activity")


def image_of(item_code):
	if not item_code:
		return None
	item = frappe.db.get_value("Item", item_code, ["image", "variant_of"], as_dict=True)
	if not item:
		return None
	return item.image or (item.variant_of and frappe.db.get_value("Item", item.variant_of, "image")) or None


def sync(item_codes=None):
	"""Copy current images onto every plan and activity of the given items (all items if none given)."""
	if item_codes is None:
		item_codes = frappe.get_all(
			"TNA Plan", filters={"item_code": ["is", "set"]}, pluck="item_code", distinct=True
		)
	for item_code in item_codes:
		image = image_of(item_code)
		for doctype in DOCTYPES:
			frappe.db.set_value(
				doctype, {"item_code": item_code}, "item_image", image, update_modified=False
			)


def on_item_update(doc, method=None):
	if frappe.flags.in_install or frappe.flags.in_migrate or not doc.has_value_changed("image"):
		return
	# a template's image also stands in for variants that have none of their own
	variants = frappe.get_all("Item", filters={"variant_of": doc.name}, pluck="name")
	sync([doc.name, *variants])
