from concurrent.futures import ThreadPoolExecutor, as_completed
from time import monotonic, sleep

import click
import frappe
from filelock import FileLock, Timeout
from frappe.commands import pass_context

from sensors import esp32
from sensors.api import record_reading

POLL_SECONDS = 2


def _sample(ip, enable_buzzer, sync_controls):
	distance = esp32.read(ip)
	if sync_controls:
		try:
			esp32.send_controls(ip, enable_buzzer)
		except esp32.DeviceError as error:
			return distance, str(error)
	return distance, None


def _poll_once(pool, synced, errors):
	devices = frappe.get_all(
		"LCPS", filters={"disable_receiving": 0}, fields=["name", "ip", "enable_buzzer"]
	)
	pending = {}
	for device in devices:
		settings = (device.ip, device.enable_buzzer)
		future = pool.submit(_sample, *settings, synced.get(device.name) != settings)
		pending[future] = (device.name, settings)

	next_synced = {}
	next_errors = {}
	for future in as_completed(pending):
		name, settings = pending[future]
		try:
			distance, error = future.result()
			record_reading(name, settings[0], distance)
			frappe.db.commit()
		except esp32.DeviceError as failure:
			frappe.db.rollback()
			error = str(failure)

		if error:
			next_errors[name] = error
			if errors.get(name) != error:
				click.echo(f"{name}: {error}", err=True)
		else:
			next_synced[name] = settings
			if name not in synced:
				click.echo(f"{name}: reading recorded and controls synchronized.")
	return next_synced, next_errors


@click.command("poll-lcps")
@click.option("--once", is_flag=True, help="Run one polling cycle and exit.")
@pass_context
def poll_lcps(context, once):
	"""Poll LCPS devices with receiving enabled on one site every two seconds."""
	if len(context.sites) != 1:
		raise click.UsageError("Specify one site with --site.")
	site = context.sites[0]
	with frappe.init_site(site):
		lock = FileLock(frappe.get_site_path("locks", "lcps-poller.lock"), timeout=0)
	try:
		lock.acquire()
	except Timeout as error:
		raise click.ClickException(f"An LCPS poller is already running for {site}.") from error

	synced, errors = {}, {}
	try:
		with ThreadPoolExecutor(max_workers=8) as pool:
			while True:
				started = monotonic()
				with frappe.init_site(site):
					if not frappe.conf.maintenance_mode:
						frappe.connect()
						synced, errors = _poll_once(pool, synced, errors)
				if once:
					if errors:
						raise click.ClickException("One or more ESP32 requests failed.")
					return
				sleep(max(0, POLL_SECONDS - (monotonic() - started)))
	finally:
		lock.release()


commands = [poll_lcps]
