# Copyright (c) 2026, prosite and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from sensors import esp32

RELAY_FIELDS = tuple(f"relay_{number}" for number in range(1, 8))


class LCPS(Document):
	def validate(self):
		try:
			self.ip = esp32.validate_ip(self.ip)
		except esp32.DeviceError as error:
			frappe.throw(_(str(error)))
		previous = self.get_doc_before_save() or {}
		if any(
			bool(self.get(field)) != bool(previous.get(field)) for field in ("enable_relay", *RELAY_FIELDS)
		):
			frappe.throw(_("Use the relay controls to change relay settings."))
