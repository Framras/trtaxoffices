# Copyright (c) 2026, Framras AS-Izmir and contributors
# For license information, please see license.txt

"""The tax offices trtaxoffices ships, kept in step with each site without overwriting its users.

The data is ``trtaxoffices/data/*.json``, rebuilt from GİB's list by ``trtaxoffices.gib_list``. It is
not a fixture: Frappe imports fixtures over the stored records on every migrate. ``sync`` runs after
install and after every migrate:

- an office not stored yet is added;
- an empty field of a stored office is filled;
- "Out of Standard" (``standard_disabled``) and "Merged Into" (``merged_into``) are ours: they are
  set to what the data says, so an office GİB closes or merges is closed on every site;
- "Disabled" (``disabled``) is the user's: never changed, nor are fields the user filled;
- a party (Customer, Supplier, Lead, Company, any non-submittable DocType linking here) on a
  merged office is moved to the office it was merged into (``move_parties``).

An office is offered on a form only when neither "Disabled" nor "Out of Standard" is set
(``search``). Offices are never renamed or deleted: submitted invoices keep the office they were
issued with.
"""

from __future__ import annotations

import json
from pathlib import Path

import frappe

from trtaxoffices.gib_list import db_key

DATA = Path(__file__).resolve().parent / "data"
OFFICE, OFFICE_TYPE = "TR Tax Offices", "TR Tax Office Type"
FILLED = ("tax_office_code", "tax_office_name", "tax_office_type", "province_code", "province_name", "district_name", "country_name")
OURS = ("standard_disabled", "merged_into")


COUNTRY_CODE = "tr"  # ISO 3166 code; ERPNext names the country differently across versions (Turkey, Türkiye)


def shipped(file: str) -> list[dict]:
    """The shipped rows, their country being the site's Country of code ``tr`` whatever it is named."""
    rows = json.loads((DATA / file).read_text(encoding="utf-8"))
    country = frappe.db.get_value("Country", {"code": COUNTRY_CODE}, "name")
    for row in rows:
        if "country_name" in row:
            row["country_name"] = country
    return rows


def sync() -> None:
    """after_install and after_migrate: add, fill and close offices; leave users' choices."""
    _sync_types()
    rows = shipped("tr_tax_offices.json")
    stored = {
        db_key(office.name): office
        for office in frappe.get_all(OFFICE, fields=["name", *FILLED, *OURS])
    }
    for row in rows:
        office = stored.get(db_key(row["name"]))
        if office is None:
            doc = frappe.get_doc({"doctype": OFFICE, **{f: row.get(f) for f in FILLED}, "standard_disabled": row.get("standard_disabled", 0)})
            doc.insert(ignore_permissions=True, set_name=row["name"])
            stored[db_key(row["name"])] = frappe._dict(name=doc.name, merged_into=None, standard_disabled=doc.standard_disabled)
            continue
        changes = {f: row[f] for f in FILLED if row.get(f) and not office.get(f)}
        if int(office.standard_disabled or 0) != int(row.get("standard_disabled") or 0):
            changes["standard_disabled"] = int(row.get("standard_disabled") or 0)
        if changes:
            frappe.db.set_value(OFFICE, office.name, changes, update_modified=False)
    # Second pass: an office may be merged into one added above.
    for row in rows:
        office = stored[db_key(row["name"])]
        target = stored.get(db_key(row.get("merged_into") or ""))
        merged_into = target.name if target else None
        if (office.merged_into or None) != merged_into:
            frappe.db.set_value(OFFICE, office.name, "merged_into", merged_into, update_modified=False)
    move_parties()


def party_links() -> list[tuple[str, str]]:
    """(DocType, fieldname) of every Link to TR Tax Offices on a non-submittable, non-child DocType
    other than TR Tax Offices itself: the parties. Submitted documents keep the office they were
    issued with."""
    fields = frappe.get_all(
        "DocField",
        filters={"fieldtype": "Link", "options": OFFICE, "parenttype": "DocType"},
        fields=["parent as dt", "fieldname"],
    ) + frappe.get_all("Custom Field", filters={"fieldtype": "Link", "options": OFFICE}, fields=["dt", "fieldname"])
    links = set()
    for field in fields:
        meta = frappe.get_meta(field.dt)
        if field.dt != OFFICE and not meta.is_submittable and not meta.istable:
            links.add((field.dt, field.fieldname))
    return sorted(links)


def move_parties() -> None:
    """Move every party on a merged office to the office it was merged into, through a chain of
    mergers to the last one. Only the parties on a merged office are touched."""
    merged = dict(frappe.get_all(OFFICE, filters={"merged_into": ["is", "set"]}, fields=["name", "merged_into"], as_list=True))
    if not merged:
        return
    for doctype, fieldname in party_links():
        used = set(frappe.get_all(doctype, filters={fieldname: ["in", list(merged)]}, pluck=fieldname, distinct=True))
        table = frappe.qb.DocType(doctype)
        for old in sorted(used):
            new = _last(old, merged)
            if new:
                frappe.qb.update(table).set(table[fieldname], new).where(table[fieldname] == old).run()


def _last(office: str, merged: dict[str, str]) -> str | None:
    """The office ``office`` ends up merged into; None for a loop in the data."""
    seen = {office}
    while office in merged:
        office = merged[office]
        if office in seen:
            return None
        seen.add(office)
    return office


def _sync_types() -> None:
    stored = set(frappe.get_all(OFFICE_TYPE, pluck="name"))
    for row in shipped("tr_tax_office_type.json"):
        if row["name"] not in stored:
            frappe.get_doc({"doctype": OFFICE_TYPE, **{k: v for k, v in row.items() if k != "name"}}).insert(
                ignore_permissions=True, set_name=row["name"]
            )


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def search(
    doctype: str, txt: str, searchfield: str, start: int, page_len: int, filters: dict | None = None, as_dict: bool = False
) -> list:
    """Link search on TR Tax Offices: only offices neither the user nor GİB closed."""
    like = f"%{txt}%"
    return frappe.get_list(
        OFFICE,
        filters={**(filters if isinstance(filters, dict) else {}), "disabled": 0, "standard_disabled": 0},
        or_filters=[[field, "like", like] for field in ("name", "tax_office_code", "province_name")],
        fields=["name", "tax_office_code", "province_name"],
        order_by="name",
        limit_start=start,
        limit_page_length=page_len,
        as_list=not as_dict,
    )
