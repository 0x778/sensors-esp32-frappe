# Sensors

Frappe v16 stores ESP32 ultrasound measurements in **LCP Reader**. Each reading
has a timestamp, a distance in centimeters, and a **Device ID** link to the
corresponding **LCPS** document. Filter LCP Reader by Device ID to see one device's history.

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
2. In Desk, create one **LCPS** record per ESP32 with its Device ID and private
   IPv4 address, such as `192.168.1.42`. Give each device a distinct IP and use DHCP
   reservations or static addresses for devices that send readings.
3. **Check connection** appears when the IP field has a value, even before saving.
   It sends one ICMP ping from the Frappe server without saving or recording a reading.
   The server needs the Linux `ping` command and ICMP access. After saving,
   **Send Controls** sends the saved **Enable Buzzer** setting.
4. Configure the ESP32 to send readings to the Frappe API below. If the firmware
   serves readings over HTTP, use the poller instead. Run one poller per site,
   separately from the normal Frappe scheduler.

```bash
bench --site YOUR_SITE poll-lcps --once  # sample and synchronize once
bench --site YOUR_SITE poll-lcps         # keep running until Ctrl+C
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
poller's output. At two seconds per sample, each device can add 43,200 readings per day.

Use **Disable Receiving** on a saved LCPS record to pause new readings for that
device. This blocks uploads and skips the device during polling. Use
**Enable Receiving** to resume. Existing LCP Reader records remain available.

### ESP32 HTTP contract

The ESP32 must be reachable **from the Frappe server** on port 80. Use a trusted,
isolated LAN: device HTTP has no authentication or encryption. Only bare IPv4
addresses in `10.0.0.0/8`, `172.16.0.0/12` or `192.168.0.0/16` are accepted.
Redirects are not followed. Respond promptly (0.8-second socket timeout).

**`GET /readings`** returns HTTP 200 with a JSON object of up to 4096 bytes.

```json
{"distance_cm": 21.75}
```

Send `distance_cm` as a finite, non-negative JSON number in centimeters.

**`POST /controls`** accepts `Content-Type: application/json` with the saved buzzer setting.

```json
{"enable_buzzer": false}
```

Set the buzzer to the supplied state and return a 2xx response such as
`204 No Content`. The poller sends settings when they change or when it reconnects.
Persist the setting across reboots or use **Send Controls** to resynchronize.

### Relay outputs

On a saved LCPS record, check **Enable Relay** to show outputs **Relay 1**
through **Relay 7**. Switching **Enable Relay** off hides the controls and leaves
the outputs in their current state. Change an individual output to send its
state to the saved device IP. Frappe updates that checkbox after the ESP32
acknowledges the change.

Frappe sends **`POST /api/method/relay`** with the `X-Relay-Key` header and one of the JSON payloads below.
Relay numbers identify logical channels 1 through 7, which the firmware maps
to GPIO pins.

| JSON body | ESP32 action |
| --- | --- |
| `{"relay":3,"on":1}` | Switch relay 3 on. |
| `{"relay":3,"on":0}` | Switch relay 3 off. |

Apply the explicit state and return a 2xx response after the command succeeds.

### Frappe API

All endpoints require authentication.

To send a measurement from the ESP32, make this request with Frappe API token
authentication for a user with **write** permission on the matching LCPS record.

```http
POST /api/method/sensors.api.receive_ultrasound
Authorization: token API_KEY:API_SECRET
Content-Type: application/json

{"distance_cm": 21.75}
```

Frappe matches the request's source IPv4 address to the **IP** field in LCPS and
returns the new LCP Reader document in `message`. Unregistered or duplicate IPs
cause the request to fail. Send directly from the ESP32, or configure a trusted
reverse proxy so the WSGI request's `REMOTE_ADDR` contains the device's IP.

For an unsaved IP, use
`POST /api/method/sensors.api.check_connection` with `{"ip":"192.168.1.42"}`.
It requires LCPS **create** or **write** permission and returns a boolean in `message`.

The following two endpoints require **write** permission on the saved LCPS
record. Use the LCPS document name in the request body.

```json
{"name": "ESP32-01"}
```

| Method and path | Frappe `message` on success |
| --- | --- |
| `POST /api/method/sensors.api.fetch_reading` | The new LCP Reader document |
| `POST /api/method/sensors.api.send_controls` | The buzzer setting accepted by the device |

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
