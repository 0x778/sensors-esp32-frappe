# Copyright (c) 2026, prosite and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_to_date, cint, flt, now_datetime

from sensors.sensors.doctype.sensors_setting.sensors_setting import get_settings


class Tank(Document):
	def validate(self):
		if self.is_new():
			settings = get_settings()
			if self.warning_threshold is None:
				self.warning_threshold = flt(settings.default_warning_threshold) or 30
			if self.critical_threshold is None:
				self.critical_threshold = flt(settings.default_critical_threshold) or 15

		if flt(self.capacity_liters) <= 0:
			frappe.throw(_("Capacity (Liters) must be greater than 0."))

		full_dist = flt(self.full_distance_cm)
		empty_dist = flt(self.empty_distance_cm)
		if (full_dist or empty_dist) and not (empty_dist > full_dist):
			frappe.throw(
				_("Distance at Empty (cm) must be greater than Distance at Full (cm).")
			)

		warning = flt(self.warning_threshold)
		critical = flt(self.critical_threshold)
		if warning and critical and critical >= warning:
			frappe.throw(
				_("Critical Threshold ({0}%) must be less than Warning Threshold ({1}%).").format(
					critical, warning
				)
			)

	def compute_level(self, distance_cm: float) -> tuple[float, float, str] | None:
		"""Return (percentage, liters, status) for a reading, or None if uncalibrated."""
		full_dist = flt(self.full_distance_cm)
		empty_dist = flt(self.empty_distance_cm)
		if not (empty_dist > full_dist):
			return None

		raw_pct = (empty_dist - flt(distance_cm)) / (empty_dist - full_dist) * 100.0
		pct = round(max(0.0, min(100.0, raw_pct)), 2)
		liters = round(flt(self.capacity_liters) * pct / 100.0, 2)

		if pct <= flt(self.critical_threshold):
			status = "Critical"
		elif pct <= flt(self.warning_threshold):
			status = "Low"
		else:
			status = "Normal"
		return pct, liters, status

	def update_from_reading(self, distance_cm: float, read_at=None) -> None:
		"""Update current tank metrics from a new LCP Reader distance."""
		self.current_distance_cm = flt(distance_cm)
		self.last_reading_at = read_at or now_datetime()

		level = self.compute_level(distance_cm)
		if level is not None:
			self.current_percentage, self.current_liters, self.status = level

		self.db_update()

		if level is not None and self.status in ("Low", "Critical"):
			self._maybe_notify_level()

	def _maybe_notify_level(self) -> None:
		settings = get_settings()
		if not (self.enable_alerts and settings.enable_automatic_alerts and settings.enable_system_notifications):
			return

		user = self.notify_user or settings.default_notify_user
		if not user:
			return

		if self.last_alert_at and settings.enable_alert_reminders:
			interval = (
				cint(settings.critical_reminder_interval_minutes) or 30
				if self.status == "Critical"
				else cint(settings.warning_reminder_interval_minutes) or 120
			)
			if self.last_alert_at > add_to_date(now_datetime(), minutes=-interval):
				return

		subject = _("{0} level alert for {1} ({2}%)").format(
			self.status, self.tank_name or self.name, self.current_percentage
		)
		frappe.get_doc(
			{
				"doctype": "Notification Log",
				"subject": subject,
				"email_content": _("Tank {0} is at {1}% ({2} L), status: {3}.").format(
					self.tank_name or self.name,
					self.current_percentage,
					self.current_liters,
					self.status,
				),
				"for_user": user,
				"type": "Alert",
				"document_type": "Tank",
				"document_name": self.name,
			}
		).insert(ignore_permissions=True)
		self.last_alert_at = now_datetime()
		self.db_set("last_alert_at", self.last_alert_at, update_modified=False)
