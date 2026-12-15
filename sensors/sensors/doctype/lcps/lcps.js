// Copyright (c) 2026, prosite and contributors
// For license information, please see license.txt

frappe.ui.form.on("LCPS", {
	setup(frm) {
		frappe.realtime.on("lcps_reading", ({ row, limit }) => {
			if (cur_frm !== frm || frm.doc?.name !== row.parent) return;
			const reads = (frm.doc.reads ??= []);
			if (reads.some((reading) => reading.name === row.name)) return;
			frappe.model.add_to_locals(row);
			reads.unshift(row);
			if (reads.length > limit) {
				const oldest = reads.pop();
				delete locals[oldest.doctype][oldest.name];
			}
			frm.refresh_field("reads");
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
