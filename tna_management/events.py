# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt
"""Single document-event entry point (hooked on every doctype).

It returns at once unless the doctype is configured in TNA Settings, so the
cost for unrelated documents is one dictionary lookup."""

import frappe


def _skip(doc):
	return (
		doc.doctype.startswith("TNA ")
		or frappe.flags.in_install
		or frappe.flags.in_migrate
		or frappe.flags.in_patch
	)


def handle(doc, method=None):
	if _skip(doc):
		return
	from tna_management.integrations import linking, reference

	if method in (
		"on_submit",
		"on_cancel",
		"before_cancel",
		"on_update_after_submit",
	) and reference.reference_config(doc.doctype):
		reference.on_document_event(doc, method)
	if method in ("on_submit", "on_cancel", "on_update", "on_trash") and linking.linked_config(doc.doctype):
		linking.on_document_event(doc, method)


def clear_config_cache(doc=None, method=None):
	frappe.local.tna_linked_config = None
