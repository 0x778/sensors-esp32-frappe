// Copyright (c) 2026, prosite and contributors
// For license information, please see license.txt

frappe.ui.form.on("ESP Settings", {
	refresh(frm) {
		frm.set_intro(
			__(
				"Save your changes first, then click Push to ESP32 to send them to http://{0}:{1}/api/method/config. ESP32 devices can also pull via /api/method/sensors.api.get_config.",
				[frm.doc.esp_ip || "192.168.88.73", frm.doc.esp_port || 80]
			),
			"blue"
		);

		if (!frm.is_dirty()) {
			frm.add_custom_button(__("Push to ESP32"), () => {
				frappe.call({
					method: "sensors.api.push_config",
					freeze: true,
					freeze_message: __("Sending configuration to ESP32..."),
					callback(r) {
						if (r.message && r.message.pushed) {
							frappe.show_alert({
								message: __("Configuration pushed to {0}", [r.message.target]),
								indicator: "green",
							});
							frm.reload_doc();
						}
					},
				});
			}).addClass("btn-primary");
		}
	},
});
