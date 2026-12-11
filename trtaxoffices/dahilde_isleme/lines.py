# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

"""DİİB on document lines (item field ``diib``, Link to TR DIIB).

A sales document's lines may name only a submitted permit of its customer, a purchase document's
only one of its own company: the permit belongs to whoever exports. The line code
(``LINE_CODE``) is typed on the line; the same fieldnames on every sales and purchase item table
let ERPNext's mapping carry both down from order to invoice. Apps that write the line code into an
e-Belge (trebelge, code 702) read it through ``line_code``."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

SALES = ("Quotation", "Sales Order", "Delivery Note", "Sales Invoice")
PURCHASE = ("Purchase Order", "Purchase Receipt", "Purchase Invoice")
FIELD = "diib"
LINE_CODE = "gib_diib_line_code"  # the buyer's DİİB line code; other apps read it through line_code
LINE_CODE_LENGTH = 11


def line_code(row) -> str:
    """The line's DİİB line code, without surrounding spaces ("" when none)."""
    return (row.get(LINE_CODE) or "").strip()


def holder(doc: Document) -> tuple[str, str | None]:
    """(holder type, holder) whose permits the document's lines may name."""
    if doc.doctype in PURCHASE:
        return "Company", doc.get("company")
    if doc.doctype == "Quotation":
        return "Customer", doc.get("party_name") if doc.get("quotation_to") == "Customer" else None
    return "Customer", doc.get("customer")


def validate_lines(doc: Document, method: str | None = None) -> None:
    """A line's permit must be submitted and belong to the document's holder: a data error, refused."""
    names = {row.get(FIELD) for row in doc.get("items") or [] if row.get(FIELD)}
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
    for row in doc.get("items") or []:
        name = row.get(FIELD)
        if not name:
            continue
        permit = permits.get(name)
        if not permit or permit.docstatus != 1:
            frappe.throw(_("Satır {0}: {1} onaylanmış bir DİİB değil.").format(row.idx, name))
        if (permit.party_type, permit.party) != (party_type, party):
            frappe.throw(
                _("Satır {0}: {1} numaralı DİİB {2} {3} adına; bu belgede yalnız {4} {5} adına bir DİİB seçilebilir.").format(
                    row.idx, permit.belge_no, _(permit.party_type), permit.party, _(party_type), party or "-"
                )
            )
