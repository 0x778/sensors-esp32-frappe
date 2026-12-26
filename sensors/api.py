from html import escape

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import cint, flt, now_datetime

from sensors import esp32
from sensors.sensors.doctype.esp_settings.esp_settings import get_esp_settings
from sensors.sensors.doctype.lcps.lcps import RELAY_FIELDS
from sensors.sensors.doctype.sensors_setting.sensors_setting import get_settings


def _ensure_monitoring_enabled():
	if not get_settings().enable_sensor_monitoring:
		raise esp32.DeviceError(_("Sensor monitoring is disabled in Sensors Setting."))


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
	tank_name = frappe.db.get_value("Tank", {"device_id": name, "enabled": 1}, "name")
	tank_doc = frappe.get_doc("Tank", tank_name) if tank_name else None
	level = tank_doc.compute_level(distance) if tank_doc else None

	payload = {
		"doctype": "LCP Reader",
		"device_id": name,
		"tank": tank_name,
		"read_at": now_datetime(),
		"distance": distance,
		"valid": 1,
	}
	if level is not None:
		payload["percentage"], payload["liters"], payload["status"] = level

	row = frappe.get_doc(payload).insert(ignore_permissions=True)
	if tank_doc:
		tank_doc.update_from_reading(distance, row.read_at)
	percentage = level[0] if level is not None else None
	_auto_control_relays(name, distance, percentage)
	return row.as_dict()


def _auto_control_relays(device_name: str, distance_cm: float, percentage: float | None = None) -> None:
	device = frappe.get_doc("LCPS", device_name)
	if not device.enable_relay:
		return

	for rule in device.get("relay_rules") or []:
		if not rule.enabled:
			continue

		value = flt(distance_cm) if rule.metric == "Distance (cm)" else percentage
		if value is None:
			continue

		open_at = flt(rule.open_threshold)
		close_at = flt(rule.close_threshold)
		if rule.open_condition == "<=":
			desired = 1 if value <= open_at else (0 if value >= close_at else None)
		else:
			desired = 1 if value >= open_at else (0 if value <= close_at else None)

		if desired is None:
			continue

		relay_number = cint(rule.relay_number)
		if not 1 <= relay_number <= len(RELAY_FIELDS):
			continue

		state_field = RELAY_FIELDS[relay_number - 1]
		if cint(device.get(state_field)) == desired:
			continue

		try:
			esp32.send_relay(device.ip, on=bool(desired), relay_number=relay_number)
			frappe.db.set_value("LCPS", device_name, state_field, desired)
		except esp32.DeviceError:
			frappe.log_error(
				frappe.get_traceback(),
				f"Auto {state_field} failed for {device_name}",
			)


def record_reading(name: str, ip: str, distance: float) -> dict:
	_ensure_monitoring_enabled()
	if _device_for_ip(ip) != name:
		raise esp32.DeviceError("The LCPS device was removed or its IP changed.")
	return _insert_reading(name, distance)


@frappe.whitelist(methods=["POST"])
def receive_ultrasound(distance_cm=None) -> dict:
	"""Store an ultrasound reading against the LCPS device at the request's source IP."""
	try:
		_ensure_monitoring_enabled()
		distance = esp32.validate_distance(distance_cm)
		print(f"Received distance: {distance} cm")
		name = _device_for_ip(frappe.request.remote_addr)
		frappe.get_doc("LCPS", name, check_permission="write")
		result = _insert_reading(name, distance)
		result["config_version"] = cint(get_esp_settings().config_version) or 1
		return result
	except esp32.DeviceError as error:
		frappe.throw(_(str(error)))


@frappe.whitelist(methods=["GET", "POST"])
def get_config() -> dict:
	"""Return runtime ESP Settings for the LCPS device at the request's source IP."""
	try:
		name = _device_for_ip(frappe.request.remote_addr)
		frappe.get_doc("LCPS", name, check_permission="read")
		settings = get_esp_settings()
		frappe.db.set_single_value("ESP Settings", "last_synced_at", now_datetime(), update_modified=False)
		return settings.as_esp_config()
	except esp32.DeviceError as error:
		frappe.throw(_(str(error)))


@frappe.whitelist(methods=["POST"])
def push_config() -> dict:
	"""Push ESP Settings JSON to the ESP32 device at esp_ip:esp_port."""
	frappe.has_permission("ESP Settings", "write", throw=True)
	settings = get_esp_settings()
	config = settings.as_esp_config()
	port = cint(settings.esp_port) or 80
	relay_key = settings.relay_key or "ahmed"
	try:
		esp32.send_config(settings.esp_ip, config, port=port, relay_key=relay_key)
	except esp32.DeviceError as error:
		frappe.throw(escape(_(str(error))))
	frappe.db.set_single_value("ESP Settings", "last_synced_at", now_datetime(), update_modified=False)
	return {
		"pushed": True,
		"target": f"http://{settings.esp_ip}:{port}/api/method/config",
		"config": config,
	}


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
		_ensure_monitoring_enabled()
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
