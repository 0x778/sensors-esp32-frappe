import frappe


def execute():
	if not frappe.db.has_column("LCP Reader", "parent"):
		return

	reader = frappe.qb.DocType("LCP Reader")
	device = frappe.qb.DocType("LCPS")
	(
		frappe.qb.update(reader)
		.set(reader.device_id, reader.parent)
		.where(reader.device_id.isnull() | (reader.device_id == ""))
		.where(reader.parenttype == "LCPS")
		.where(reader.parentfield == "reads")
		.where(reader.parent.isin(frappe.qb.from_(device).select(device.name)))
		.run()
	)
