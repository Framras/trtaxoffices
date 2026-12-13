# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

"""DİİB on document lines: the permit (item field ``diib``, Link to TR DIIB) and one of its lines
(``diib_line``, Link to the permit's child row TR DIIB Line).

A sales document's lines may name only a submitted permit of its customer, a purchase document's
only one of its own company: the permit belongs to whoever exports. Stock documents (Stock Entry,
Material Request, Pick List) may name any submitted permit, optionally.

A permit's lines (TR DIIB → Satırlar) hold their own line code and DİİB Tanım, for that permit only;
they are bound to no Item. A document line chooses one of its permit's lines and gets its code
(``LINE_CODE``) and Tanım (``TANIM``):
- sales lines: the code only from there, shown read-only and set again on every save, so nothing
  typed or imported stays;
- purchase lines: from there too, except a received e-Fatura's code (trebelge), which stays
  read-only (``LINE_CODE_FIXED``); such a code chooses the permit's line with that code; a code
  typed without a line stays;
- stock lines: from there, else as typed.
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
PERMIT_LINE_FIELD = "diib_line"  # the chosen line of the permit (TR DIIB Line)
LINE_CODE = "gib_diib_line_code"  # the buyer's DİİB line code; other apps read it through line_code
LINE_CODE_FIXED = "gib_diib_line_code_fixed"  # purchase lines: the code came from a received e-Fatura
LINE_CODE_LENGTH = 11
TANIM = "diib_tanim"  # the permit line's DİİB Tanım, read-only on every line
PERMIT = "TR DIIB"
PERMIT_LINE = "TR DIIB Line"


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


def item_tables() -> dict[str, str]:
    """Item table DocType -> its document, for every document whose lines name a permit."""
    return {
        frappe.get_meta(doctype).get_field(ITEMS.get(doctype, "items")).options: doctype
        for doctype in SALES + PURCHASE + STOCK
    }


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
            PERMIT,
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


def permit_lines(permits: set[str]) -> dict[str, list[frappe._dict]]:
    """Permit -> its lines (``name``, ``line_code``, ``tanim``), in their order."""
    permits = sorted({permit for permit in permits if permit})
    found: dict[str, list[frappe._dict]] = {permit: [] for permit in permits}
    if not permits:
        return found
    for line in frappe.get_all(
        PERMIT_LINE,
        filters={"parenttype": PERMIT, "parentfield": "lines", "parent": ["in", permits]},
        fields=["name", "parent", "line_code", "tanim"],
        order_by="idx asc",
    ):
        found[line.parent].append(line)
    return found


def fill_line_codes(doc: Document, method: str | None = None) -> None:
    """Every line gets the code and Tanım of its permit's chosen line. A chosen line of another
    permit is a data error, refused."""
    if doc.doctype not in SALES + PURCHASE + STOCK:
        return
    document_rows = rows(doc)
    found = permit_lines({row.get(FIELD) for row in document_rows})
    for row in document_rows:
        lines = found.get(row.get(FIELD)) or []
        by_name = {line.name: line for line in lines}
        chosen = row.get(PERMIT_LINE_FIELD)
        if chosen and row.get(FIELD) and chosen not in by_name:
            frappe.throw(_("Satır {0}: seçilen DİİB satırı {1} DİİB'ine ait değil.").format(row.idx, row.get(FIELD)))
        line = by_name.get(chosen)
        if not line and doc.doctype not in SALES and line_code(row):
            # a received or typed code chooses the permit's line with that code, if there is one
            line = next((each for each in lines if each.line_code == line_code(row)), None)
        setattr(row, PERMIT_LINE_FIELD, line.name if line else None)
        setattr(row, TANIM, line.tanim if line else None)
        if doc.doctype in SALES:
            setattr(row, LINE_CODE, line.line_code if line else None)
        elif line and not row.get(LINE_CODE_FIXED):
            setattr(row, LINE_CODE, line.line_code)


def lines_in_use(names: list[str]) -> dict[str, list[str]]:
    """Permit line -> the documents whose lines name it (``diib_line``)."""
    used: dict[str, list[str]] = {}
    if not names:
        return used
    for table, doctype in item_tables().items():
        for row in frappe.get_all(
            table,
            filters={PERMIT_LINE_FIELD: ["in", names], "parenttype": doctype},
            fields=[PERMIT_LINE_FIELD, "parent"],
            distinct=True,
        ):
            used.setdefault(row.get(PERMIT_LINE_FIELD), []).append(f"{_(doctype)} {row.parent}")
    return used


@frappe.whitelist()
def search_lines(doctype: str, txt: str, searchfield: str, start: int, page_len: int, filters: dict | str | None = None) -> list:
    """The chosen permit's lines for a document line's ``diib_line``: by code, Tanım or row name (the
    form checks a chosen value by its name)."""
    filters = frappe.parse_json(filters) or {}
    permit = filters.get("diib")
    if not permit or not frappe.has_permission(PERMIT, "read", permit):
        return []
    txt = (txt or "").strip()
    if txt.replace(".", "").isdigit():  # a code typed as the DİİB prints it: 26.2.06176.013
        txt = txt.replace(".", "")
    return frappe.get_all(
        PERMIT_LINE,
        filters={"parenttype": PERMIT, "parentfield": "lines", "parent": permit},
        or_filters=[[field, "like", f"%{txt}%"] for field in ("name", "line_code", "tanim")] if txt else None,
        fields=["name", "line_code", "tanim"],
        order_by="idx asc",
        start=start,
        page_length=page_len,
        as_list=True,
    )


@frappe.whitelist()
def line_for(diib: str, diib_line: str) -> dict | None:
    """The chosen permit line's ``line_code`` and ``tanim``, for the form; the server sets the same
    again on save."""
    if not diib or not diib_line or not frappe.has_permission(PERMIT, "read", diib):
        return None
    line = next((line for line in permit_lines({diib}).get(diib, []) if line.name == diib_line), None)
    return {"line_code": line.line_code, "tanim": line.tanim} if line else None
