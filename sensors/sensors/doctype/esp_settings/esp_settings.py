# Copyright (c) 2026, prosite and contributors
# For license information, please see license.txt

from ipaddress import IPv4Address

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, flt

from sensors import esp32


def get_esp_settings() -> "ESPSettings":
	"""Return the cached ESP Settings singleton."""
	return frappe.get_cached_doc("ESP Settings")


class ESPSettings(Document):
	def validate(self):
		for fieldname, label in (
			("esp_ip", _("ESP32 IP Address")),
			("server_ip", _("Frappe Server IP")),
		):
			value = (self.get(fieldname) or "").strip()
			try:
				self.set(fieldname, esp32.validate_ip(value))
			except esp32.DeviceError as error:
				frappe.throw(_("{0}: {1}").format(label, str(error)))

		for fieldname, label in (
			("gateway", _("Gateway")),
			("subnet", _("Subnet Mask")),
			("dns1", _("Primary DNS")),
			("dns2", _("Secondary DNS")),
		):
			value = (self.get(fieldname) or "").strip()
			if not value:
				continue
			try:
				self.set(fieldname, str(IPv4Address(value)))
			except ValueError:
				frappe.throw(_("{0}: Enter a valid IPv4 address.").format(label))

		for fieldname, label in (
			("esp_port", _("ESP32 HTTP Port")),
			("ota_port", _("OTA Port")),
			("server_port", _("Frappe Server Port")),
		):
			port = cint(self.get(fieldname))
			if not 1 <= port <= 65535:
				frappe.throw(_("{0} must be between 1 and 65535.").format(label))

		positive_fields = (
			("sensor_interval_ms", _("Sensor Interval (ms)")),
			("send_interval_ms", _("Send Interval (ms)")),
			("timeout_us", _("Echo Timeout (us)")),
			("wifi_retry_ms", _("Wi-Fi Retry Interval (ms)")),
		)
		for fieldname, label in positive_fields:
			if cint(self.get(fieldname)) <= 0:
				frappe.throw(_("{0} must be greater than 0.").format(label))

		min_dist = flt(self.min_distance_cm)
		max_dist = flt(self.max_distance_cm)
		if min_dist < 0:
			frappe.throw(_("Min Distance (cm) cannot be negative."))
		if max_dist <= min_dist:
			frappe.throw(_("Max Distance (cm) must be greater than Min Distance (cm)."))

		# Bump config_version on save so ESP32 devices pull the updated config
		self.config_version = cint(self.config_version) + 1

	def as_esp_config(self) -> dict:
		return {
			"server_ip": (self.server_ip or "192.168.88.94").strip(),
			"server_port": cint(self.server_port) or 8001,
			"gateway": (self.gateway or "192.168.88.1").strip(),
			"subnet": (self.subnet or "255.255.255.0").strip(),
			"dns1": (self.dns1 or "192.168.88.1").strip(),
			"dns2": (self.dns2 or "8.8.8.8").strip(),
			"wifi_retry_ms": cint(self.wifi_retry_ms) or 15000,
			"wifi_ssid": (self.wifi_ssid or "").strip(),
			"wifi_password": self.get_password("wifi_password", raise_exception=False) or "",
			"api_key": (self.api_key or "").strip(),
			"api_secret": self.get_password("api_secret", raise_exception=False) or "",
		}
