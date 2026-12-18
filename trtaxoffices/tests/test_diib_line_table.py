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
