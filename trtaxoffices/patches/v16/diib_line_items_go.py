# Copyright (c) 2026, Framras AS-Izmir and contributors
# For license information, please see license.txt

"""A DİİB's lines are its own child table (TR DIIB → Satırlar) and bound to no Item, so the
DocType that tied them to items (TR DIIB Line Item) goes. Its table held only links to Items."""

import frappe

DOCTYPE = "TR DIIB Line Item"


def execute() -> None:
	if frappe.db.exists("DocType", DOCTYPE):
		frappe.delete_doc("DocType", DOCTYPE, ignore_permissions=True, force=True)
