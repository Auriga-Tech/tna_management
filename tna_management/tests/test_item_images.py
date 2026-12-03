# Copyright (c) 2026, Auriga IT and contributors
# For license information, please see license.txt

import frappe
from frappe.tests import IntegrationTestCase

from tna_management import item_images
from tna_management.tests.utils import make_item


class TestItemImages(IntegrationTestCase):
	def test_image_follows_item_and_template(self):
		item = frappe.get_doc("Item", make_item("TNA-IMG-ITEM", "All Item Groups"))
		item.image = "/files/tna-img-a.png"
		item.save()
		self.assertEqual(item_images.image_of(item.name), "/files/tna-img-a.png")

		item.image = None
		item.save()
		self.assertIsNone(item_images.image_of(item.name))
		self.assertIsNone(item_images.image_of(None))
