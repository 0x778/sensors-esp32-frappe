# Copyright (c) 2026, prosite and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt


def get_settings() -> "SensorsSetting":
	"""Return the cached Sensors Setting singleton."""
	return frappe.get_cached_doc("Sensors Setting")


class SensorsSetting(Document):
	def validate(self):
		warning = flt(self.default_warning_threshold)
		critical = flt(self.default_critical_threshold)
		if warning and critical and critical >= warning:
			frappe.throw(
				_("Default Critical Threshold ({0}%) must be less than Default Warning Threshold ({1}%).").format(
					critical, warning
				)
			)

		if flt(self.alert_recovery_margin) < 0:
			frappe.throw(_("Alert Recovery Margin cannot be negative."))

		positive_fields = (
			("default_reading_interval_seconds", _("Default Reading Interval (Seconds)")),
			("default_offline_timeout_seconds", _("Default Offline Timeout (Seconds)")),
			("consecutive_invalid_readings", _("Consecutive Invalid Readings")),
			("maximum_reading_age_minutes", _("Maximum Reading Age (Minutes)")),
			("warning_reminder_interval_minutes", _("Warning Reminder Interval (Minutes)")),
			("critical_reminder_interval_minutes", _("Critical Reminder Interval (Minutes)")),
			("reading_retention_days", _("Reading Retention Days")),
			("raw_payload_retention_days", _("Raw Payload Retention Days")),
			("maximum_future_clock_skew_seconds", _("Maximum Future Clock Skew (Seconds)")),
		)
		for fieldname, label in positive_fields:
			if cint(self.get(fieldname)) <= 0:
				frappe.throw(_("{0} must be greater than 0.").format(label))

		if cint(self.maximum_notification_retries) < 0:
			frappe.throw(_("Maximum Notification Retries cannot be negative."))

		if cint(self.maximum_notification_retries) > 0 and cint(self.notification_retry_interval_minutes) <= 0:
			frappe.throw(_("Notification Retry Interval (Minutes) must be greater than 0."))
