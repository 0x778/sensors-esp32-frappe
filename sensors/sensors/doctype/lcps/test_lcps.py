# Copyright (c) 2026, prosite and Contributors
# See license.txt

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase, UnitTestCase

from sensors import api, esp32
from sensors.commands import _poll_once

IP = "192.168.1.42"
SAMPLE = b'{"buzzer_status":false,"ir_sensor_status":1,"buzzer_frequency_hz":2400,"buzzer_duration_ms":50}'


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
		self.assertEqual(esp32.read(IP)["buzzer_frequence"], 2400)
		self.assertEqual(client.request.call_args.args, ("GET", "/readings"))
		response.status = 204
		esp32.send_controls(IP, 1, 0)
		self.assertEqual(client.request.call_args.args, ("POST", "/controls"))
		body = json.loads(client.request.call_args.kwargs["body"])
		self.assertEqual(body, {"enable_ir": True, "enable_buzzer": False})
		self.assertIs(body["enable_buzzer"], False)
		self.assertIs(body["enable_ir"], True)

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
			SAMPLE.replace(b"false", b'"0"'),
			SAMPLE.replace(b"50", b"-1"),
		):
			response.read.return_value = data
			with self.subTest(data=data[:60]), self.assertRaises(esp32.DeviceError):
				esp32.read(IP)

	@patch("sensors.commands.frappe")
	@patch("sensors.commands.record_reading")
	@patch("sensors.esp32.send_controls")
	@patch("sensors.esp32.read", return_value={"ir_sensor_status": 1, "buzzar_status": 0})
	def test_poll_retries_controls_without_losing_readings(self, read, send, record, framework):
		device = frappe._dict(name="LCPS-test", ip=IP, enable_ir=1, enable_buzzer=0)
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
			send.assert_called_with(IP, 1, 1)
			read.side_effect = esp32.DeviceError("offline")
			state = _poll_once(pool, *state)
			read.side_effect = None
			_poll_once(pool, *state)
		self.assertEqual(read.call_count, 6)
		self.assertEqual(record.call_count, 5)
		self.assertEqual(send.call_count, 4)


class IntegrationTestLCPS(IntegrationTestCase):
	def setUp(self):
		super().setUp()
		self.device = frappe.get_doc(
			{"doctype": "LCPS", "device_id": frappe.generate_hash(length=12), "ip": IP, "enable_ir": 1}
		).insert()

	@patch("sensors.esp32.subprocess.run")
	def test_check_connection_uses_unsaved_ip_without_writing(self, run):
		run.return_value.returncode = 0
		draft_ip = "192.168.1.43"
		self.assertTrue(api.check_connection(ip=f" {draft_ip} "))
		self.assertEqual(run.call_args.args[0], ["ping", "-n", "-c", "1", "-W", "2", draft_ip])
		self.device.reload()
		self.assertEqual(self.device.ip, IP)
		self.assertFalse(self.device.reads)

	@patch("sensors.esp32.ping")
	def test_check_connection_requires_lcps_permission(self, ping):
		with patch.object(frappe, "has_permission", side_effect=[False, frappe.PermissionError]):
			with self.assertRaises(frappe.PermissionError):
				api.check_connection(ip=IP)
		ping.assert_not_called()

	@patch("sensors.esp32._request", return_value=SAMPLE)
	def test_append_only_history_survives_stale_form_save(self, request):
		with patch.object(api, "READS_LIMIT", 2):
			for index in range(1, 4):
				row = api.fetch_reading(self.device.name)
				self.assertEqual(row.idx, index)
				self.assertEqual(row.buzzar_status, 0)
				self.assertEqual(row.ir_sensor_status, 1)
				self.assertEqual(row.buzzer_frequence, 2400)
				self.assertEqual(row.buzzer_duration_ms, 50)
				self.assertTrue(row.read_at)
			self.device.enable_buzzer = 1
			self.device.save()
			self.device.reload()
			self.assertEqual([row.idx for row in self.device.reads], [3, 2])
			self.assertEqual(frappe.db.count("LCP Reader", {"parent": self.device.name}), 3)
			api.send_controls(self.device.name)
			request.assert_called_with(IP, "POST", "/controls", {"enable_ir": True, "enable_buzzer": True})

	@patch("sensors.esp32._request", return_value=b"{}")
	def test_invalid_reading_is_not_stored(self, request):
		with self.assertRaises(frappe.ValidationError):
			api.fetch_reading(self.device.name)
		self.assertEqual(frappe.db.count("LCP Reader", {"parent": self.device.name}), 0)

	@patch("sensors.esp32._request")
	def test_write_access_required(self, request):
		with patch.object(
			frappe.model.document.Document, "check_permission", side_effect=frappe.PermissionError
		) as check:
			for method in (api.fetch_reading, api.send_controls):
				with self.assertRaises(frappe.PermissionError):
					method(self.device.name)
				check.assert_called_with("write")
		request.assert_not_called()
