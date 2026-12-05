# Copyright (c) 2026, Framras AS-Izmir and contributors
# For license information, please see license.txt

"""Tax offices stop being fixtures: "Disabled" becomes the user's, "Out of Standard" ours.

Until now every migrate imported the fixture over the stored offices, so each "Disabled" was the
fixture's. Those offices get "Out of Standard" (and "Merged Into") from the data, and "Disabled"
is cleared on them; an office the data does not close keeps its "Disabled".
"""

import frappe

from trtaxoffices.tax_offices import OFFICE, shipped, sync


def execute() -> None:
	sync()
	ours = [row["name"] for row in shipped("tr_tax_offices.json") if row.get("standard_disabled")]
	if not ours:
		return
	table = frappe.qb.DocType(OFFICE)
	frappe.qb.update(table).set(table.disabled, 0).where(table.name.isin(ours) & (table.disabled == 1)).run()
