import frappe
from frappe import _
from frappe.utils import add_days, add_to_date, cint, now_datetime

from sensors.sensors.doctype.sensors_setting.sensors_setting import get_settings


def _should_notify(user: str, subject: str, device_name: str, reminder_minutes: int | None) -> bool:
	filters = {
		"for_user": user,
		"document_type": "LCPS",
		"document_name": device_name,
		"subject": subject,
		"read": 0,
	}
	if reminder_minutes is not None:
		filters["creation"] = (">", add_to_date(now_datetime(), minutes=-reminder_minutes))
	return not frappe.db.exists("Notification Log", filters)


def _notify_offline(device_name: str, seconds_since_last_reading: int, settings) -> None:
	if not settings.enable_automatic_alerts or not settings.enable_system_notifications:
		return
	user = settings.default_notify_user
	if not user:
		return

	subject = _("LCPS device {0} is offline").format(device_name)
	reminder_minutes = (
		cint(settings.warning_reminder_interval_minutes) or 120 if settings.enable_alert_reminders else None
	)
	if not _should_notify(user, subject, device_name, reminder_minutes):
		return

	frappe.get_doc(
		{
			"doctype": "Notification Log",
			"subject": subject,
			"email_content": _("No reading received from {0} for {1} seconds.").format(
				device_name, seconds_since_last_reading
			),
			"for_user": user,
			"type": "Alert",
			"document_type": "LCPS",
			"document_name": device_name,
		}
	).insert(ignore_permissions=True)


def check_offline_devices():
	"""Alert when active LCPS devices stop sending readings past the configured timeout."""
	settings = get_settings()
	if not settings.enable_sensor_monitoring or not settings.enable_offline_monitoring:
		return

	timeout = cint(settings.default_offline_timeout_seconds) or 300
	now = now_datetime()
	devices = frappe.get_all("LCPS", filters={"disable_receiving": 0}, pluck="name")

	for device_name in devices:
		last_read_at = frappe.db.get_value(
			"LCP Reader", {"device_id": device_name}, "read_at", order_by="read_at desc"
		)
		if not last_read_at:
			continue
		elapsed = int((now - last_read_at).total_seconds())
		if elapsed > timeout:
			_notify_offline(device_name, elapsed, settings)


def cleanup_old_readings():
	"""Delete LCP Reader records older than the configured retention period."""
	settings = get_settings()
	if not settings.enable_automatic_cleanup:
		return

	retention_days = cint(settings.reading_retention_days)
	if retention_days <= 0:
		return

	cutoff = add_days(now_datetime(), -retention_days)
	frappe.db.delete("LCP Reader", {"read_at": ("<", cutoff)})
