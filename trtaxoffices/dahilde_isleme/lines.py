# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

"""DİİB on document lines (item field ``diib``, Link to TR DIIB).

A sales document's lines may name only a submitted permit of its customer, a purchase document's
only one of its own company: the permit belongs to whoever exports. Stock documents (Stock Entry,
Material Request, Pick List) may name any submitted permit, optionally.

A permit's lines (TR DIIB Line, linked to the permit) each have their own line code and DİİB Tanım
and list the items they hold for; an item is on at most one line of a permit. A document line that names a
permit gets the code (``LINE_CODE``) and Tanım (``TANIM``) of the permit's line for its item:
- sales lines: only from there, shown read-only and set again on every save, so nothing typed or
  imported stays;
- purchase lines: from there too, except a received e-Fatura's code (trebelge), which stays
  read-only (``LINE_CODE_FIXED``); a code typed for an item the permit does not list stays;
- stock lines: from there when the permit lists the item, else as typed.
The same fieldnames on every item table let ERPNext's mapping carry them from order to invoice.
Apps that write the line code into an e-Belge (trebelge, code 702) read it through ``line_code``."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

SALES = ("Quotation", "Sales Order", "Delivery Note", "Sales Invoice")
PURCHASE = ("Purchase Order", "Purchase Receipt", "Purchase Invoice")
# Stock documents: a line may name any submitted permit (a customer's or our own), optionally.
STOCK = ("Stock Entry", "Material Request", "Pick List")
ITEMS = {"Pick List": "locations"}  # the item table of a document, when it is not "items"
FIELD = "diib"
LINE_CODE = "gib_diib_line_code"  # the buyer's DİİB line code; other apps read it through line_code
LINE_CODE_FIXED = "gib_diib_line_code_fixed"  # purchase lines: the code came from a received e-Fatura
LINE_CODE_LENGTH = 11
TANIM = "diib_tanim"  # the permit line's DİİB Tanım, read-only on every line
PERMIT_LINE = "TR DIIB Line"
PERMIT_LINE_ITEM = "TR DIIB Line Item"


def line_code(row) -> str:
    """The line's DİİB line code, without surrounding spaces ("" when none)."""
    return (row.get(LINE_CODE) or "").strip()


def dotted_line_code(code: str | None) -> str:
    """The line code as the DİİB prints it, for text written for people (notes): 26206176013 ->
    26.2.06176.013 (year, type, serial, line). Stored and sent to GİB without dots; a value that is
    not 11 digits is returned as it is."""
    code = (code or "").strip()
    if len(code) == LINE_CODE_LENGTH and code.isdigit():
        return f"{code[:2]}.{code[2]}.{code[3:8]}.{code[8:]}"
    return code


def rows(doc: Document) -> list:
    """The document's item lines."""
    return doc.get(ITEMS.get(doc.doctype, "items")) or []


def holder(doc: Document) -> tuple[str | None, str | None]:
    """(holder type, holder) whose permits the document's lines may name; (None, None): anyone's."""
    if doc.doctype in STOCK:
        return None, None
    if doc.doctype in PURCHASE:
        return "Company", doc.get("company")
    if doc.doctype == "Quotation":
        return "Customer", doc.get("party_name") if doc.get("quotation_to") == "Customer" else None
    return "Customer", doc.get("customer")


def validate_lines(doc: Document, method: str | None = None) -> None:
    """A line's permit must be submitted and belong to the document's holder: a data error, refused.
    On stock documents any submitted permit may be named."""
    names = {row.get(FIELD) for row in rows(doc) if row.get(FIELD)}
    if not names:
        return
    party_type, party = holder(doc)
    permits = {
        p.name: p
        for p in frappe.get_all(
            "TR DIIB",
            filters={"name": ["in", list(names)]},
            fields=["name", "belge_no", "party_type", "party", "docstatus"],
        )
    }
    for row in rows(doc):
        name = row.get(FIELD)
        if not name:
            continue
        permit = permits.get(name)
        if not permit or permit.docstatus != 1:
            frappe.throw(_("Satır {0}: {1} onaylanmış bir DİİB değil.").format(row.idx, name))
        if party_type and (permit.party_type, permit.party) != (party_type, party):
            frappe.throw(
                _("Satır {0}: {1} numaralı DİİB {2} {3} adına; bu belgede yalnız {4} {5} adına bir DİİB seçilebilir.").format(
                    row.idx, permit.belge_no, _(permit.party_type), permit.party, _(party_type), party or "-"
                )
            )


def permit_lines(pairs: set[tuple[str, str]]) -> dict[tuple[str, str], frappe._dict]:
    """(permit, item) -> the permit's line for the item (``line_code``, ``tanim``)."""
    pairs = {(permit, item) for permit, item in pairs if permit and item}
    if not pairs:
        return {}
    permits = sorted({permit for permit, _item in pairs})
    items = sorted({item for _permit, item in pairs})
    found = frappe.get_all(
        PERMIT_LINE_ITEM,
        filters={"parenttype": PERMIT_LINE, "item": ["in", items]},
        fields=["parent", "item"],
    )
    lines = {
        line.name: line
        for line in frappe.get_all(
            PERMIT_LINE,
            filters={"name": ["in", sorted({row.parent for row in found}) or [""]], "diib": ["in", permits]},
            fields=["name", "diib", "line_code", "tanim"],
        )
    }
    return {
        (lines[row.parent].diib, row.item): lines[row.parent]
        for row in found
        if row.parent in lines and (lines[row.parent].diib, row.item) in pairs
    }


def fill_line_codes(doc: Document, method: str | None = None) -> None:
    """Every line that names a permit gets the code and Tanım of the permit's line for its item."""
    if doc.doctype not in SALES + PURCHASE + STOCK:
        return
    lines = rows(doc)
    found = permit_lines({(row.get(FIELD), row.get("item_code")) for row in lines})
    for row in lines:
        line = found.get((row.get(FIELD), row.get("item_code")))
        setattr(row, TANIM, line.tanim if line else None)
        if doc.doctype in SALES:
            setattr(row, LINE_CODE, line.line_code if line else None)
        elif line and not row.get(LINE_CODE_FIXED):
            setattr(row, LINE_CODE, line.line_code)


@frappe.whitelist()
def line_for(diib: str, item_code: str) -> dict | None:
    """The permit's line for the item (``line_code``, ``tanim``), for the form; the server sets the
    same again on save."""
    if not diib or not item_code or not frappe.has_permission("TR DIIB", "read", diib):
        return None
    line = permit_lines({(diib, item_code)}).get((diib, item_code))
    return {"line_code": line.line_code, "tanim": line.tanim} if line else None
