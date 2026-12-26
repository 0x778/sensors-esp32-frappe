# Copyright (c) 2026, prosite and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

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
		self._validate_relay_rules()

	def _validate_relay_rules(self):
		seen = set()
		for rule in self.get("relay_rules") or []:
			number = cint(rule.relay_number)
			if not 1 <= number <= len(RELAY_FIELDS):
				frappe.throw(_("Relay number must be between 1 and {0}.").format(len(RELAY_FIELDS)))
			if number in seen:
				frappe.throw(_("Duplicate automation rule for Relay {0}.").format(number))
			seen.add(number)

			open_at = flt(rule.open_threshold)
			close_at = flt(rule.close_threshold)
			if rule.open_condition == "<=" and close_at < open_at:
				frappe.throw(
					_("Relay {0}: Close At ({1}) must be greater than or equal to Open At ({2}).").format(
						number, close_at, open_at
					)
				)
			if rule.open_condition == ">=" and close_at > open_at:
				frappe.throw(
					_("Relay {0}: Close At ({1}) must be less than or equal to Open At ({2}).").format(
						number, close_at, open_at
					)
				)
