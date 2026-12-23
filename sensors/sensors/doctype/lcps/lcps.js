// Copyright (c) 2026, prosite and contributors
// For license information, please see license.txt

frappe.ui.form.on("LCPS", {
	refresh(frm) {
		render_relay_controls(frm);
		if (frm.is_new() || !frm.has_perm("write")) return;

		const disabled = Boolean(frm.doc.disable_receiving);
		const label = disabled ? __("Enable Receiving") : __("Disable Receiving");
		frm.add_custom_button(label, async () => {
			if (frm.is_dirty()) return frappe.msgprint(__("Save the device first."));

			await frappe.call({
				method: "sensors.api.set_receiving_disabled",
				args: { name: frm.doc.name, disabled: !disabled },
				freeze: true,
				freeze_message: __("Updating receiving…"),
			});
			await frm.reload_doc();
		});
	},

	async check_connection(frm) {
		const ip = frm.doc.ip?.trim();
		if (!ip) return;
		const { message: reachable } = await frappe.call({
			method: "sensors.api.check_connection",
			args: { ip },
			freeze: true,
			freeze_message: __("Pinging device…"),
		});
		frappe.msgprint({
			title: __("Check connection"),
			message: reachable
				? __("{0} replied to the ping.", [ip])
				: __("No ping reply from {0}. Check the IP address and network connection.", [ip]),
			indicator: reachable ? "green" : "orange",
		});
	},

	async send_controls(frm) {
		if (frm.is_dirty()) return frappe.msgprint(__("Save the device first."));
		await frappe.call({
			method: "sensors.api.send_controls",
			args: { name: frm.doc.name },
			freeze: true,
			freeze_message: __("Sending controls…"),
		});
		frappe.show_alert({ message: __("Controls sent."), indicator: "green" });
	},
});

function render_relay_controls(frm) {
	const parent = frm.fields_dict.relay_controls.$wrapper.empty();
	if (frm.is_new()) return;

	const can_write = frm.has_perm("write");

	function add_checkbox(fieldname, label, relay_number) {
		const saved_value = Boolean(frm.doc[fieldname]);
		const input = $("<input>", { type: "checkbox" })
			.prop("checked", saved_value)
			.prop("disabled", !can_write)
			.on("change", async () => {
				const on = input.prop("checked");
				input.prop("checked", saved_value);
				if (frm.is_dirty()) return frappe.msgprint(__("Save the device first."));

				const args = { name: frm.doc.name, on };
				if (relay_number !== undefined) args.relay_number = relay_number;
				await frappe.call({
					method: "sensors.api.set_relay",
					args,
					freeze: true,
					freeze_message: __("Updating relay…"),
				});
				await frm.reload_doc();
			});

		const label_element = $("<label>").append(input, " ", $("<span>").text(label));
		$("<div>", { class: "checkbox" }).append(label_element).appendTo(parent);
	}

	add_checkbox("enable_relay", __("Enable Relay"));
	if (frm.doc.enable_relay) {
		for (let number = 1; number <= 7; number++) {
			add_checkbox(`relay_${number}`, __("Relay {0}", [number]), number);
		}
	}
}
