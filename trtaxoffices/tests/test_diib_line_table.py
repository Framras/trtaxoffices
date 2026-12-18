# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

from unittest.mock import call, patch

import frappe
from frappe.tests import UnitTestCase

from trtaxoffices.patches.v16 import diib_line_parent_columns


class TestDIIBLineTable(UnitTestCase):
	def test_patch_adds_only_the_missing_parent_columns(self):
		with (
			patch.object(frappe.db, "has_column", side_effect=lambda doctype, column: column == "parenttype"),
			patch.object(frappe.db, "add_index") as add_index,
			patch.object(diib_line_parent_columns, "add_column") as add_column,
		):
			diib_line_parent_columns.execute()
		self.assertCountEqual(
			add_column.call_args_list, [call("TR DIIB Line", "parent", "Data"), call("TR DIIB Line", "parentfield", "Data")]
		)
		add_index.assert_called_once_with("TR DIIB Line", ["parent"], index_name="parent")


class TestLineCodesOfThePermit(UnitTestCase):
	def _warned(self, belge_no, *codes):
		permit = frappe.get_doc({"doctype": "TR DIIB", "belge_no": belge_no, "lines": [{"line_code": code, "idx": i} for i, code in enumerate(codes, 1)]})
		with patch.object(frappe, "msgprint") as msgprint:
			permit.validate_lines()
		return msgprint.call_args.args[0] if msgprint.called else None

	def test_a_code_of_another_permit_is_said_not_refused(self):
		message = self._warned("2026/D1-06176", "26.2.06176.013", "26202896005", "25206176001")
		self.assertIn("2 (26.2.02896.005), 3 (25.2.06176.001)", message)
		self.assertNotIn("06176.013", message)

	def test_nothing_is_said_when_the_codes_fit_or_the_number_is_written_another_way(self):
		self.assertIsNone(self._warned("2026/D1-06176", "26206176013"))
		self.assertIsNone(self._warned("2026/D1-176", "26200176013"))
		self.assertIsNone(self._warned("D1-06176", "26202896005"))
