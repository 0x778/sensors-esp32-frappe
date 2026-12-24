// Copyright (c) 2026, prosite and contributors
// For license information, please see license.txt

frappe.ui.form.on("Tank", {
	refresh(frm) {
		if (!frm.is_new() && frm.doc.device_id) {
			frm.add_custom_button(__("Read Sensor Now"), () => {
				frappe.call({
					method: "sensors.api.fetch_reading",
					args: { name: frm.doc.device_id },
					freeze: true,
					freeze_message: __("Reading sensor..."),
					callback(r) {
						if (r.message) {
							const pct =
								r.message.percentage !== undefined && r.message.percentage !== null
									? ` (${r.message.percentage}%)`
									: "";
							frappe.show_alert({
								message: __("Reading saved: {0} cm{1}", [r.message.distance, pct]),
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
