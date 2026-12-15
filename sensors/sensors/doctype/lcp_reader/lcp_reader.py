# Copyright (c) 2026, prosite and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document


class LCPReader(Document):
	pass


def on_doctype_update():
	frappe.db.add_index("LCP Reader", ["parent", "idx"])
