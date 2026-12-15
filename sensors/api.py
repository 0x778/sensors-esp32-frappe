import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import now_datetime

from sensors import esp32

READS_LIMIT = 100


def record_reading(name: str, ip: str, reading: dict) -> dict:
	if frappe.db.get_value("LCPS", name, "ip", for_update=True) != ip:
		raise esp32.DeviceError("LCPS was removed or its IP changed during polling.")

	parent = {"parent": name, "parenttype": "LCPS", "parentfield": "reads"}
	last_idx = frappe.db.get_value("LCP Reader", parent, "idx", order_by="idx desc", for_update=True)
	row = frappe.get_doc(
		{
			"doctype": "LCP Reader",
			**parent,
			"idx": (last_idx or 0) + 1,
			"read_at": now_datetime(),
			**reading,
		}
	)
	row.db_insert()
	frappe.clear_document_cache("LCPS", name)
	result = row.as_dict()
	frappe.publish_realtime(
		"lcps_reading",
		{"row": result, "limit": READS_LIMIT},
		doctype="LCPS",
		docname=name,
		after_commit=True,
	)
	return result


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
		return record_reading(device.name, device.ip, esp32.read(device.ip))
	except esp32.DeviceError as error:
		frappe.throw(_(str(error)))


@frappe.whitelist(methods=["POST"])
def send_controls(name: str) -> dict:
	"""Send only the two saved enable flags to the device."""
	device = frappe.get_doc("LCPS", name, check_permission="write")
	try:
		return esp32.send_controls(device.ip, device.enable_ir, device.enable_buzzer)
	except esp32.DeviceError as error:
		frappe.throw(_(str(error)))
