# Copyright (c) 2026, Framras AS-Izmir and contributors
# For license information, please see license.txt

"""A customer's DİİB definitions leave the item: the permit's own lines hold them (TR DIIB → DİİB
Satırları), so Item → Customer Items loses "DİİB Tanım" and "DİİB Satır Kodu".

Only the two field definitions go. Frappe keeps a removed custom field's column, so any value
already typed stays in the database, for the user to carry into the permits' lines."""

import frappe

FIELDS = ("Item Customer Detail-diib_tanim", "Item Customer Detail-gib_diib_line_code")


def execute() -> None:
	for name in FIELDS:
		if frappe.db.exists("Custom Field", name):
			frappe.delete_doc("Custom Field", name, ignore_permissions=True, force=True)
