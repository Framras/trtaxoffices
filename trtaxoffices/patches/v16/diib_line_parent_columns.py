# Copyright (c) 2026, Framras AS-Izmir and contributors
# For license information, please see license.txt

"""TR DIIB Line became the child table of TR DIIB. Frappe adds a child table's parent columns when it creates
the table or when the DocType is saved by hand, not when migrate turns an existing DocType into a child table.
A site that had the DocType before could not save any DİİB (Unknown column 'parent'). An index on ``parent``
comes with them, as on every child table."""

import frappe
from frappe.database.schema import add_column

DOCTYPE = "TR DIIB Line"


def execute() -> None:
	for column in frappe.db.CHILD_TABLE_COLUMNS:
		if not frappe.db.has_column(DOCTYPE, column):
			add_column(DOCTYPE, column, "Data")
	frappe.clear_cache(doctype=DOCTYPE)
	frappe.db.add_index(DOCTYPE, ["parent"], index_name="parent")
