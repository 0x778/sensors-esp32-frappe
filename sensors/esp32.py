import json
import subprocess
from http.client import HTTPConnection, HTTPException
from ipaddress import IPv4Address, IPv4Network

LAN_NETWORKS = tuple(IPv4Network(network) for network in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
MAX_READING_BYTES = 4096


class DeviceError(Exception):
	pass


def validate_ip(ip: str) -> str:
	try:
		address = IPv4Address(ip)
	except ValueError:
		raise DeviceError("Enter a private IPv4 address without a port or URL.") from None
	if not any(address in network for network in LAN_NETWORKS):
		raise DeviceError("The ESP32 must have a private LAN IPv4 address.")
	return str(address)


def ping(ip: str) -> bool:
	address = validate_ip(ip)
	try:
		result = subprocess.run(
			["ping", "-n", "-c", "1", "-W", "2", address],
			stdout=subprocess.DEVNULL,
			stderr=subprocess.DEVNULL,
			timeout=3,
		)
	except subprocess.TimeoutExpired:
		return False
	except OSError as error:
		raise DeviceError(
			"Cannot run ping on the Frappe server. Check installation and permissions."
		) from error

	if result.returncode not in (0, 1):
		raise DeviceError("Ping failed on the Frappe server. Check network access and ICMP permissions.")
	return result.returncode == 0


def _request(ip: str, method: str, path: str, payload: dict | None = None) -> bytes:
	connection = HTTPConnection(validate_ip(ip), timeout=0.8)
	headers = {"Connection": "close", "Accept": "application/json"}
	body = None
	if payload is not None:
		body = json.dumps(payload)
		headers["Content-Type"] = "application/json"
	try:
		connection.request(method, path, body=body, headers=headers)
		with connection.getresponse() as response:
			if not 200 <= response.status < 300:
				raise DeviceError(f"ESP32 {method} {path} returned HTTP {response.status}.")
			if method == "POST":
				return b""
			data = response.read(MAX_READING_BYTES + 1)
			if len(data) > MAX_READING_BYTES:
				raise DeviceError("ESP32 reading exceeds 4096 bytes.")
			return data
	except (OSError, HTTPException) as error:
		raise DeviceError(f"ESP32 {method} {path} failed. Check the IP and connection.") from error
	finally:
		connection.close()


def read(ip: str) -> dict:
	try:
		data = json.loads(_request(ip, "GET", "/readings"))
	except (ValueError, RecursionError) as error:
		raise DeviceError("ESP32 returned invalid JSON.") from error
	if not isinstance(data, dict):
		raise DeviceError("Expected a JSON object from the ESP32.")

	def status(key):
		value = data.get(key)
		if not isinstance(value, int) or value not in (0, 1):
			raise DeviceError(f"Expected true, false, 0 or 1 for {key}.")
		return int(value)

	def measurement(key):
		value = data.get(key, 0)
		if type(value) is not int or not 0 <= value <= 2_147_483_647:
			raise DeviceError(f"Expected a non-negative integer for {key}.")
		return value

	return {
		"buzzar_status": status("buzzer_status"),
		"ir_sensor_status": status("ir_sensor_status"),
		"buzzer_frequence": measurement("buzzer_frequency_hz"),
		"buzzer_duration_ms": measurement("buzzer_duration_ms"),
	}


def send_controls(ip: str, enable_ir: int, enable_buzzer: int) -> dict:
	controls = {"enable_ir": bool(int(enable_ir)), "enable_buzzer": bool(int(enable_buzzer))}
	_request(ip, "POST", "/controls", controls)
	return controls
