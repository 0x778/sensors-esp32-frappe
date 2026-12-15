# Sensors

Frappe v16 polls ESP32 devices over HTTP. Each saved **LCPS** document represents one
device. Its **Reads** table stores the reported IR and buzzer states, independently
of the two checkboxes that specify what should be enabled.

### Installation

You can install this app using the [bench](https://github.com/frappe/bench) CLI:

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app $URL_OF_THIS_REPO --branch version-16
bench --site YOUR_SITE install-app sensors
```

### Run the connector

1. On an existing installation, run `bench --site YOUR_SITE migrate` from the Bench
   directory and restart the Frappe processes to load the new code.
2. In Desk, create an **LCPS** record with a unique Device ID and a private IPv4
   address, e.g. `192.168.1.42`. Use one record per ESP32.
3. **Check connection** appears when the IP field has a value, even before saving.
   It sends one ICMP ping from the Frappe server without saving or recording a reading.
   The server needs the Linux `ping` command and ICMP access. A reply confirms
   network reachability, not the ESP32 HTTP endpoints. After saving, **Send Controls**
   immediately sends the saved checkbox values.
4. Run one poller per site, separately from the normal Frappe scheduler:

```bash
bench --site YOUR_SITE poll-lcps --once  # sample and synchronize once
bench --site YOUR_SITE poll-lcps         # keep running; Ctrl+C stops it
```

For development, add `lcps: bench --site YOUR_SITE poll-lcps` to your Bench
`Procfile` to run it with `bench start`. In production, supervise the continuous
command as a separate service with automatic restart. Do not start both copies.

The server targets one GET every two seconds per device, even with Desk closed.
It polls up to eight devices concurrently and does not overlap cycles. Slow or
unreachable devices may extend a cycle. Failed or invalid GETs never create fake
readings. The poller sends the saved settings after the first successful GET,
when settings change, and after reconnecting. A failed POST is retried on the
next successful poll without discarding that reading. Errors appear in the
poller's output. A checkbox controls the feature, not the polling process.

Reads are append-only and timestamped by Frappe. The form shows the latest 100
rows, newest first, and updates via Frappe realtime. Refresh the form if Socket.IO
is unavailable. All older rows remain in `LCP Reader`: at two seconds per sample
each device can add 43,200 rows per day. Plan for storage and backups.

### ESP32 HTTP contract

The ESP32 must be reachable **from the Frappe server** on port 80. Use a trusted,
isolated LAN: device HTTP has no authentication or encryption. Only bare IPv4
addresses in `10.0.0.0/8`, `172.16.0.0/12` or `192.168.0.0/16` are accepted.
Redirects are not followed. Respond promptly (0.8-second socket timeout).

**`GET /readings`** — Return HTTP 200 with a JSON object, at most 4096 bytes:

```json
{
  "buzzer_status": false,
  "ir_sensor_status": true,
  "buzzer_frequency_hz": 0,
  "buzzer_duration_ms": 0
}
```

Both statuses are required (booleans or integer `0`/`1`). Report whether the
buzzer is active and whether the IR sensor detects an object. Keep responding
even when features are disabled. Frequency and duration are optional non-negative
integers, defaulting to zero. Frappe maps the wire names to the existing fields
`buzzar_status`, `ir_sensor_status`, `buzzer_frequence` and `buzzer_duration_ms`.

**`POST /controls`** — Accept `Content-Type: application/json` with exactly:

```json
{"enable_ir": true, "enable_buzzer": false}
```

Set both features to the supplied states, rather than toggling them. Return a
2xx response (e.g. `204 No Content`) after applying the settings. The poller
does not send unchanged settings on every cycle, so persist them across reboots
or use **Send Controls** to resynchronize.

### Frappe API

All endpoints require authentication. For an unsaved IP, use
`POST /api/method/sensors.api.check_connection` with `{"ip":"192.168.1.42"}`.
It requires LCPS **create** or **write** permission and returns a boolean in `message`.

The following two endpoints require **write** permission on the saved LCPS
record. Use its document name, not an arbitrary IP. Example request body for both:

```json
{"name": "ESP32-01"}
```

| Method and path | Frappe `message` on success |
| --- | --- |
| `POST /api/method/sensors.api.fetch_reading` | The newly inserted Reads child row |
| `POST /api/method/sensors.api.send_controls` | The two checkbox values accepted by the device |

Run the tests on a test site with `bench --site YOUR_TEST_SITE run-tests --module sensors.sensors.doctype.lcps.test_lcps`. They simulate device responses; no hardware is needed.

### Contributing

This app uses `pre-commit` for code formatting and linting. Please [install pre-commit](https://pre-commit.com/#installation) and enable it for this repository:

```bash
cd apps/sensors
pre-commit install
```

Pre-commit is configured to use the following tools for checking and formatting your code:

- ruff
- eslint
- prettier
- pyupgrade

### License

mit
