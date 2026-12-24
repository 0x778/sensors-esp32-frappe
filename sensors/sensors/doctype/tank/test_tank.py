# Copyright (c) 2026, prosite and contributors
# See license.txt

import frappe
from frappe.tests import UnitTestCase


class UnitTestTank(UnitTestCase):
	def test_compute_level_calibrated(self):
		tank = frappe.get_doc(
			{
				"doctype": "Tank",
				"tank_name": "Test Tank",
				"tank_shape": "Vertical Cylindrical",
				"capacity_liters": 1000,
				"location": "Main Site",
				"full_distance_cm": 20,
				"empty_distance_cm": 120,
				"warning_threshold": 30,
				"critical_threshold": 15,
			}
		)
		self.assertEqual(tank.compute_level(20), (100.0, 1000.0, "Normal"))
		self.assertEqual(tank.compute_level(70), (50.0, 500.0, "Normal"))
		self.assertEqual(tank.compute_level(95), (25.0, 250.0, "Low"))
		self.assertEqual(tank.compute_level(110), (10.0, 100.0, "Critical"))
		self.assertEqual(tank.compute_level(150), (0.0, 0.0, "Critical"))
		self.assertEqual(tank.compute_level(5), (100.0, 1000.0, "Normal"))

	def test_compute_level_uncalibrated(self):
		tank = frappe.get_doc(
			{
				"doctype": "Tank",
				"tank_name": "Uncalibrated Tank",
				"tank_shape": "Rectangular",
				"capacity_liters": 500,
				"location": "Yard",
			}
		)
		self.assertIsNone(tank.compute_level(50))
