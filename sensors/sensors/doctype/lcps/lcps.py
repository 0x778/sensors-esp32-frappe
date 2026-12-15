# Copyright (c) 2026, prosite and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from sensors import api, esp32


class LCPS(Document):
	def validate(self):
		try:
			self.ip = esp32.validate_ip(self.ip)
		except esp32.DeviceError as error:
			frappe.throw(_(str(error)))
		previous = self.get_doc_before_save()
		self.set("reads", previous.reads if previous else [])

	def _load_child_table_from_db(self, fieldname, child_doctype):
		if fieldname != "reads":
			return super()._load_child_table_from_db(fieldname, child_doctype)
		return frappe.db.get_values(
			child_doctype,
			{"parent": self.name, "parenttype": self.doctype, "parentfield": fieldname},
			"*",
			as_dict=True,
			order_by="idx desc",
			limit=api.READS_LIMIT,
		)

	def update_child_table(self, fieldname, df=None):
		"""Never reconcile the append-only readings against a partial or stale form."""
		if fieldname != "reads":
			super().update_child_table(fieldname, df)
