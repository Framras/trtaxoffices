# Copyright (c) 2026, Framras AS-Izmir and contributors
# For license information, please see license.txt

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from trtaxoffices.patches.v16 import gib_2026_06_replacements as replacements_patch

OLD = "_Test Old Malmüd. (ADANA)"
NEW = "_Test Old V.D. (ADANA)"


def _office(name: str, office_type: str, disabled: int) -> None:
	if not frappe.db.exists("TR Tax Offices", name):
		frappe.get_doc(
			{
				"doctype": "TR Tax Offices",
				"name": name,
				"country_name": "Turkey",
				"province_code": "01",
				"province_name": "ADANA",
				"tax_office_name": "_Test Old",
				"tax_office_type": office_type,
				"disabled": disabled,
			}
		).db_insert()


class TestReplacementsPatch(IntegrationTestCase):
	def test_master_data_is_repointed_and_old_record_kept(self):
		_office(OLD, "Malmüd.", 1)
		_office(NEW, "V.D.", 0)
		customer = frappe.get_doc(
			{
				"doctype": "Customer",
				"customer_name": "_Test Tax Office Customer",
				"customer_group": frappe.db.get_value("Customer Group", {"is_group": 0}),
				"territory": frappe.db.get_value("Territory", {"is_group": 0}),
				"vergi_dairesi": OLD,
			}
		).insert(ignore_mandatory=True)  # other apps' mandatory fields are not what is tested

		with TemporaryDirectory() as tmp:
			data = Path(tmp) / "replacements.json"
			data.write_text(json.dumps({OLD: NEW}), encoding="utf-8")
			with patch.object(replacements_patch, "REPLACEMENTS", data):
				replacements_patch.execute()

		self.assertEqual(frappe.db.get_value("Customer", customer.name, "vergi_dairesi"), NEW)
		self.assertTrue(frappe.db.exists("TR Tax Offices", OLD))

	def test_only_master_doctypes_are_touched(self):
		links = replacements_patch.master_links()
		self.assertIn(("Customer", "vergi_dairesi"), links)
		for doctype, _fieldname in links:
			self.assertFalse(frappe.get_meta(doctype).is_submittable, doctype)
