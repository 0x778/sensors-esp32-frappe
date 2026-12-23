from html import escape

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import now_datetime

from sensors import esp32
from sensors.sensors.doctype.lcps.lcps import RELAY_FIELDS


def _device_for_ip(ip: str) -> str:
	ip = esp32.validate_ip(ip)
	devices = frappe.db.get_values(
		"LCPS", {"ip": ip}, ["name", "disable_receiving"], as_dict=True, limit=2, order_by=None, for_update=True
	)
	if not devices:
		raise esp32.DeviceError(_("No LCPS device is registered for IP {0}.").format(ip))
	if len(devices) > 1:
		raise esp32.DeviceError(_("Multiple LCPS devices use IP {0}. Assign each device its own IP.").format(ip))
	device = devices[0]
	_check_receiving(device)
	return device.name


def _check_receiving(device):
	if device.disable_receiving:
		raise esp32.DeviceError(_("Receiving is disabled for device {0}.").format(device.name))


def _insert_reading(name: str, distance: float) -> dict:
	row = frappe.get_doc(
		{
			"doctype": "LCP Reader",
			"device_id": name,
			"read_at": now_datetime(),
			"distance": distance,
		}
	).insert(ignore_permissions=True)
	return row.as_dict()


def record_reading(name: str, ip: str, distance: float) -> dict:
	if _device_for_ip(ip) != name:
		raise esp32.DeviceError("The LCPS device was removed or its IP changed.")
	return _insert_reading(name, distance)


@frappe.whitelist(methods=["POST"])
def receive_ultrasound(distance_cm=None) -> dict:
	"""Store an ultrasound reading against the LCPS device at the request's source IP."""
	try:
		distance = esp32.validate_distance(distance_cm)
		print(f"Received distance: {distance} cm")
		name = _device_for_ip(frappe.request.remote_addr)
		frappe.get_doc("LCPS", name, check_permission="write")
		return _insert_reading(name, distance)
	except esp32.DeviceError as error:
		frappe.throw(_(str(error)))


@frappe.whitelist(methods=["POST"])
def set_receiving_disabled(name: str, disabled: bool) -> None:
	"""Pause or resume readings for a saved LCPS device."""
	device = frappe.get_doc("LCPS", name, for_update=True, check_permission="write")
	disabled_value = int(disabled)
	if device.disable_receiving != disabled_value:
		device.disable_receiving = disabled_value
		device.save()


@frappe.whitelist(methods=["POST"])
def set_relay(name: str, on: bool, relay_number: int | None = None) -> None:
	"""Enable relay controls in LCPS or send an individual relay command."""
	device = frappe.get_doc("LCPS", name, for_update=True, check_permission="write")
	if relay_number is None:
		frappe.db.set_value("LCPS", name, "enable_relay", int(on))
		return
	if not 1 <= relay_number <= len(RELAY_FIELDS):
		frappe.throw(_("Relay number must be between 1 and {0}.").format(len(RELAY_FIELDS)))
	if not device.enable_relay:
		frappe.throw(_("Enable the relay before changing individual outputs."))

	try:
		esp32.send_relay(device.ip, on=on, relay_number=relay_number)
	except esp32.DeviceError as error:
		frappe.throw(escape(_(str(error))))

	frappe.db.set_value("LCPS", name, RELAY_FIELDS[relay_number - 1], int(on))


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=10, seconds=60)
def check_connection(ip: str) -> bool:
	"""Ping the address entered in LCPS without saving the form or recording a reading."""
	if not frappe.has_permission("LCPS", "create"):
		frappe.has_permission("LCPS", "write", throw=True)
	try:
		return esp32.ping(ip.strip())
	except esp32.DeviceError as error:
		frappe.throw(_(str(error)))


@frappe.whitelist(methods=["POST"])
def fetch_reading(name: str) -> dict:
	"""Fetch and store one sample for a saved LCPS device."""
	device = frappe.get_doc("LCPS", name, check_permission="write")
	try:
		_check_receiving(device)
		return record_reading(device.name, device.ip, esp32.read(device.ip))
	except esp32.DeviceError as error:
		frappe.throw(_(str(error)))


@frappe.whitelist(methods=["POST"])
def send_controls(name: str) -> dict:
	"""Send the saved buzzer setting to the device."""
	device = frappe.get_doc("LCPS", name, check_permission="write")
	try:
		return esp32.send_controls(device.ip, device.enable_buzzer)
	except esp32.DeviceError as error:
		frappe.throw(_(str(error)))
