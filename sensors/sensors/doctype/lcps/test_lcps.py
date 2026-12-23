# Copyright (c) 2026, prosite and Contributors
# See license.txt

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase, UnitTestCase
from werkzeug.wrappers import Request

from sensors import api, esp32
from sensors.commands import _poll_once

IP = "192.168.1.42"
DISTANCE = 21.75
SAMPLE = b'{"distance_cm":21.75}'


class TestESP32(UnitTestCase):
	@patch("sensors.esp32.subprocess.run")
	def test_ping_only_accepts_private_addresses(self, run):
		for ip in ("", "127.0.0.1", "8.8.8.8", "192.168.1.42:80", "192.168.1.42; echo"):
			with self.subTest(ip=ip), self.assertRaises(esp32.DeviceError):
				esp32.ping(ip)
		run.assert_not_called()

	@patch("sensors.esp32.subprocess.run")
	def test_ping_handles_no_reply_and_server_errors(self, run):
		run.return_value.returncode = 1
		self.assertFalse(esp32.ping(IP))
		run.side_effect = subprocess.TimeoutExpired("ping", 3)
		self.assertFalse(esp32.ping(IP))
		run.side_effect = FileNotFoundError()
		with self.assertRaises(esp32.DeviceError):
			esp32.ping(IP)

	@patch("sensors.esp32.HTTPConnection")
	def test_wire_format(self, connection):
		client = connection.return_value
		response = client.getresponse.return_value.__enter__.return_value
		response.status = 200
		response.read.return_value = SAMPLE
		self.assertEqual(esp32.read(IP), DISTANCE)
		self.assertEqual(client.request.call_args.args, ("GET", "/readings"))
		response.status = 204
		esp32.send_controls(IP, 0)
		self.assertEqual(client.request.call_args.args, ("POST", "/controls"))
		body = json.loads(client.request.call_args.kwargs["body"])
		self.assertEqual(body, {"enable_buzzer": False})
		self.assertIs(body["enable_buzzer"], False)

	@patch("sensors.esp32.HTTPConnection")
	def test_relay_http_error_reports_device_response(self, connection):
		response = connection.return_value.getresponse.return_value.__enter__.return_value
		response.status = 409
		response.read.return_value = b'{"error":"Relay is disabled"}'
		with self.assertRaisesRegex(esp32.DeviceError, "HTTP 409.*Relay is disabled"):
			esp32.send_relay(IP, on=True, relay_number=1)
		response.read.assert_called_once_with(esp32.MAX_ERROR_BYTES)

		response.read.side_effect = TimeoutError
		with self.assertRaisesRegex(esp32.DeviceError, r"returned HTTP 409\.$"):
			esp32.send_relay(IP, on=True, relay_number=1)

	@patch("sensors.esp32.HTTPConnection")
	def test_invalid_addresses_and_responses(self, connection):
		for ip in (
			"localhost",
			"127.0.0.1",
			"169.254.169.254",
			"8.8.8.8",
			"192.168.1.1:80",
			"http://10.0.0.1",
		):
			with self.subTest(ip=ip), self.assertRaises(esp32.DeviceError):
				esp32.read(ip)
		connection.assert_not_called()
		response = connection.return_value.getresponse.return_value.__enter__.return_value
		response.status = 302
		with self.assertRaises(esp32.DeviceError):
			esp32.read(IP)
		response.status = 200
		for data in (
			b"x" * 4097,
			b"not json",
			b"[]",
			b"{}",
			b'{"distance_cm":"0"}',
			b'{"distance_cm":false}',
			b'{"distance_cm":-1}',
			b'{"distance_cm":1e999}',
			b'{"distance_cm":NaN}',
		):
			response.read.return_value = data
			with self.subTest(data=data[:60]), self.assertRaises(esp32.DeviceError):
				esp32.read(IP)

	@patch("sensors.commands.frappe")
	@patch("sensors.commands.record_reading")
	@patch("sensors.esp32.send_controls")
	@patch("sensors.esp32.read", return_value=DISTANCE)
	def test_poll_retries_controls_without_losing_readings(self, read, send, record, framework):
		device = frappe._dict(name="LCPS-test", ip=IP, enable_buzzer=0)
		framework.get_all.return_value = [device]
		send.side_effect = [esp32.DeviceError("offline"), None, None, None]
		with ThreadPoolExecutor(max_workers=1) as pool:
			state = _poll_once(pool, {}, {})
			self.assertIn(device.name, state[1])
			state = _poll_once(pool, *state)
			state = _poll_once(pool, *state)
			self.assertEqual(send.call_count, 2)
			device.enable_buzzer = 1
			state = _poll_once(pool, *state)
			send.assert_called_with(IP, 1)
			read.side_effect = esp32.DeviceError("offline")
			state = _poll_once(pool, *state)
			read.side_effect = None
			_poll_once(pool, *state)
		self.assertEqual(read.call_count, 6)
		self.assertEqual(record.call_count, 5)
		self.assertEqual(send.call_count, 4)
		framework.get_all.assert_called_with(
			"LCPS", filters={"disable_receiving": 0}, fields=["name", "ip", "enable_buzzer"]
		)


class IntegrationTestLCPS(IntegrationTestCase):
	def setUp(self):
		super().setUp()
		frappe.db.savepoint("lcps_test")
		self.addCleanup(frappe.db.rollback, save_point="lcps_test")
		self.device = self.make_device(IP)

	def make_device(self, ip):
		return frappe.get_doc({"doctype": "LCPS", "device_id": frappe.generate_hash(), "ip": ip}).insert()

	def push_reading(self, ip, distance=DISTANCE):
		request = Request.from_values(
			environ_overrides={"REMOTE_ADDR": ip},
			headers={"X-Forwarded-For": IP},
		)
		with patch.object(frappe.local, "request", request, create=True):
			return api.receive_ultrasound(distance)

	@patch("sensors.esp32.subprocess.run")
	def test_check_connection_uses_unsaved_ip_without_writing(self, run):
		run.return_value.returncode = 0
		draft_ip = "192.168.1.43"
		self.assertTrue(api.check_connection(ip=f" {draft_ip} "))
		self.assertEqual(run.call_args.args[0], ["ping", "-n", "-c", "1", "-W", "2", draft_ip])
		self.device.reload()
		self.assertEqual(self.device.ip, IP)
		self.assertFalse(frappe.db.exists("LCP Reader", {"device_id": self.device.name}))

	@patch("sensors.esp32.ping")
	def test_check_connection_requires_lcps_permission(self, ping):
		with patch.object(frappe, "has_permission", side_effect=[False, frappe.PermissionError]):
			with self.assertRaises(frappe.PermissionError):
				api.check_connection(ip=IP)
		ping.assert_not_called()

	@patch("sensors.esp32._request", return_value=SAMPLE)
	def test_fetch_creates_standalone_readings(self, request):
		for _ in range(3):
			row = api.fetch_reading(self.device.name)
			self.assertEqual(row.device_id, self.device.name)
			self.assertEqual(row.distance, DISTANCE)
			self.assertTrue(row.read_at)
		self.device.enable_buzzer = 1
		self.device.save()
		self.assertEqual(frappe.db.count("LCP Reader", {"device_id": self.device.name}), 3)
		api.send_controls(self.device.name)
		request.assert_called_with(IP, "POST", "/controls", {"enable_buzzer": True})

	def test_push_uses_source_ip_to_link_device(self):
		other = self.make_device("192.168.1.43")
		result = self.push_reading(other.ip, distance=0)
		row = frappe.get_doc("LCP Reader", result.name)
		self.assertEqual(row.device_id, other.name)
		self.assertEqual(row.distance, 0)
		self.assertTrue(row.read_at)
		self.assertFalse(frappe.db.exists("LCP Reader", {"device_id": self.device.name}))

	def test_push_rejects_unknown_and_ambiguous_source_ips(self):
		with self.assertRaisesRegex(frappe.ValidationError, "No LCPS device"):
			self.push_reading("192.168.1.43")
		other = self.make_device(IP)
		with self.assertRaisesRegex(frappe.ValidationError, "Multiple LCPS devices"):
			self.push_reading(IP)
		for name in (self.device.name, other.name):
			self.assertFalse(frappe.db.exists("LCP Reader", {"device_id": name}))

	@patch("sensors.esp32._request")
	def test_disable_receiving_is_per_device_and_can_be_reversed(self, request):
		other = self.make_device("192.168.1.43")
		initial_reading = self.push_reading(IP)
		api.set_receiving_disabled(self.device.name, True)
		with self.assertRaisesRegex(frappe.ValidationError, "Receiving is disabled"):
			self.push_reading(IP)
		with self.assertRaisesRegex(frappe.ValidationError, "Receiving is disabled"):
			api.fetch_reading(self.device.name)
		request.assert_not_called()
		with self.assertRaisesRegex(esp32.DeviceError, "Receiving is disabled"):
			api.record_reading(self.device.name, IP, DISTANCE)
		self.assertEqual(self.push_reading(other.ip).device_id, other.name)
		self.assertTrue(frappe.db.exists("LCP Reader", initial_reading.name))
		api.set_receiving_disabled(self.device.name, False)
		self.assertEqual(self.push_reading(IP).device_id, self.device.name)

	@patch("sensors.esp32._request")
	def test_only_individual_relay_controls_send_device_commands(self, request):
		name = self.device.name
		with self.assertRaisesRegex(frappe.ValidationError, "Enable the relay"):
			api.set_relay(name, True, relay_number=3)
		request.assert_not_called()

		api.set_relay(name, True)
		request.assert_not_called()
		api.set_relay(name, True, relay_number=3)
		request.assert_called_with(
			IP, "POST", "/api/method/relay", {"relay": 3, "on": 1}, extra_headers={"X-Relay-Key": "ahmed"}
		)
		self.assertIs(type(request.call_args.args[3]["on"]), int)
		self.assertEqual(frappe.db.get_value("LCPS", name, "relay_3"), 1)
		api.set_relay(name, False, relay_number=3)
		request.assert_called_with(
			IP, "POST", "/api/method/relay", {"relay": 3, "on": 0}, extra_headers={"X-Relay-Key": "ahmed"}
		)
		self.assertIs(type(request.call_args.args[3]["on"]), int)

		api.set_relay(name, True, relay_number=7)
		request.reset_mock()
		api.set_relay(name, False)
		request.assert_not_called()
		device = frappe.get_doc("LCPS", name)
		self.assertFalse(device.enable_relay)
		self.assertEqual(device.relay_7, 1)

	@patch("sensors.esp32._request")
	def test_relay_state_changes_only_after_device_acknowledges(self, request):
		name = self.device.name
		with self.assertRaisesRegex(frappe.ValidationError, "Relay number"):
			api.set_relay(name, True, relay_number=8)
		request.assert_not_called()
		api.set_relay(name, True)
		request.side_effect = esp32.DeviceError("Device offline")
		with self.assertRaisesRegex(frappe.ValidationError, "Device offline"):
			api.set_relay(name, True, relay_number=1)
		self.assertEqual(frappe.db.get_value("LCPS", name, "relay_1"), 0)

	@patch("sensors.esp32._request", return_value=b"{}")
	def test_invalid_reading_is_not_stored(self, request):
		with self.assertRaises(frappe.ValidationError):
			api.fetch_reading(self.device.name)
		with self.assertRaises(frappe.ValidationError):
			self.push_reading(IP, distance=None)
		self.assertFalse(frappe.db.exists("LCP Reader", {"device_id": self.device.name}))

	@patch("sensors.esp32._request")
	def test_write_access_required(self, request):
		with patch.object(
			frappe.model.document.Document, "check_permission", side_effect=frappe.PermissionError
		) as check:
			for method in (api.fetch_reading, api.send_controls):
				with self.assertRaises(frappe.PermissionError):
					method(self.device.name)
			with self.assertRaises(frappe.PermissionError):
				self.push_reading(IP)
			with self.assertRaises(frappe.PermissionError):
				api.set_receiving_disabled(self.device.name, True)
			with self.assertRaises(frappe.PermissionError):
				api.set_relay(self.device.name, True)
				check.assert_called_with("write")
		request.assert_not_called()
