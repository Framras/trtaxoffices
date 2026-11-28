# Copyright (c) 2026, Framras AS-Izmir and contributors
# For license information, please see license.txt

"""Point master data at the current tax office after GİB's list of 2026-06-18.

Earlier records are kept (disabled by the fixture), never renamed or deleted: submitted
invoices keep the office they were issued with. Only non-submittable DocTypes (Customer,
Supplier, Lead, Company, ...) that link to TR Tax Offices are repointed.
"""

import json
from pathlib import Path

import frappe

REPLACEMENTS = Path(__file__).resolve().parent.parent / "data" / "replacements_2026_06_18.json"


def master_links() -> list[tuple[str, str]]:
	"""(DocType, fieldname) of every Link to TR Tax Offices on a non-submittable DocType."""
	fields = frappe.get_all(
		"DocField",
		filters={"fieldtype": "Link", "options": "TR Tax Offices", "parenttype": "DocType"},
		fields=["parent as dt", "fieldname"],
	) + frappe.get_all(
		"Custom Field",
		filters={"fieldtype": "Link", "options": "TR Tax Offices"},
		fields=["dt", "fieldname"],
	)
	return sorted(
		{(f.dt, f.fieldname) for f in fields if not frappe.get_meta(f.dt).is_submittable and not frappe.get_meta(f.dt).istable}
	)


def execute() -> None:
	replacements: dict[str, str] = json.loads(REPLACEMENTS.read_text(encoding="utf-8"))
	for doctype, fieldname in master_links():
		table = frappe.qb.DocType(doctype)
		for old, new in replacements.items():
			frappe.qb.update(table).set(table[fieldname], new).where(table[fieldname] == old).run()
