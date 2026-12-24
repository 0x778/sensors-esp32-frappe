import json
import subprocess
from http.client import HTTPConnection, HTTPException
from ipaddress import IPv4Address, IPv4Network

LAN_NETWORKS = tuple(IPv4Network(network) for network in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
MAX_READING_BYTES = 4096
MAX_ERROR_BYTES = 512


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


def _request(
	ip: str,
	method: str,
	path: str,
	payload: dict | None = None,
	*,
	port: int = 80,
	extra_headers: dict[str, str] | None = None,
) -> bytes:
	connection = HTTPConnection(validate_ip(ip), port=port, timeout=2.0)
	headers = {"Connection": "close", "Accept": "application/json"}
	if extra_headers:
		headers.update(extra_headers)
	body = None
	if payload is not None:
		body = json.dumps(payload)
		headers["Content-Type"] = "application/json"
	try:
		connection.request(method, path, body=body, headers=headers)
		with connection.getresponse() as response:
			if not 200 <= response.status < 300:
				message = f"ESP32 {method} {path} returned HTTP {response.status}."
				try:
					detail = " ".join(response.read(MAX_ERROR_BYTES).decode("utf-8", errors="replace").split())
				except (OSError, HTTPException):
					detail = ""
				raise DeviceError(f"{message} Device response: {detail}" if detail else message)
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


def validate_distance(value: object) -> float:
	if type(value) not in (int, float) or not 0 <= value < 10**12:
		raise DeviceError("Expected a finite, non-negative distance_cm below 10^12.")
	return float(value)


def read(ip: str) -> float:
	try:
		data = json.loads(_request(ip, "GET", "/readings"))
	except (ValueError, RecursionError) as error:
		raise DeviceError("ESP32 returned invalid JSON.") from error
	if not isinstance(data, dict):
		raise DeviceError("Expected a JSON object from the ESP32.")

	return validate_distance(data.get("distance_cm"))


def send_controls(ip: str, enable_buzzer: int) -> dict:
	controls = {"enable_buzzer": bool(int(enable_buzzer))}
	_request(ip, "POST", "/controls", controls)
	return controls


def send_relay(ip: str, *, on: bool, relay_number: int) -> None:
	from sensors.sensors.doctype.esp_settings.esp_settings import get_esp_settings

	command = {"relay": relay_number, "on": int(on)}
	print(command)
	relay_key = get_esp_settings().relay_key or "ahmed"
	_request(ip, "POST", "/api/method/relay", command, extra_headers={"X-Relay-Key": relay_key})


def send_config(ip: str, config: dict, *, port: int = 80, relay_key: str = "ahmed") -> None:
	_request(
		ip,
		"POST",
		"/api/method/config",
		config,
		port=int(port) or 80,
		extra_headers={"X-Relay-Key": relay_key},
	)
