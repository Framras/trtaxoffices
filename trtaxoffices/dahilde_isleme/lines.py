# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

"""DİİB on document lines (item field ``diib``, Link to TR DIIB).

A sales document's lines may name only a submitted permit of its customer, a purchase document's
only one of its own company: the permit belongs to whoever exports. The line code
(``LINE_CODE``) on a sales line is defined only on the item: its Customer Items row for the
customer, else for the customer's group (as ERPNext finds the customer's item code). The line shows
it read-only and every save sets it again, so nothing typed or imported stays. On a purchase line
it is typed, except a received e-Fatura's code (trebelge), which is read-only (``LINE_CODE_FIXED``).
The same fieldnames on every item table let ERPNext's mapping carry them from order to invoice.
Apps that write the line code into an e-Belge (trebelge, code 702) read it through ``line_code``."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

SALES = ("Quotation", "Sales Order", "Delivery Note", "Sales Invoice")
PURCHASE = ("Purchase Order", "Purchase Receipt", "Purchase Invoice")
FIELD = "diib"
LINE_CODE = "gib_diib_line_code"  # the buyer's DİİB line code; other apps read it through line_code
LINE_CODE_FIXED = "gib_diib_line_code_fixed"  # purchase lines: the code came from a received e-Fatura
LINE_CODE_LENGTH = 11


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


def customer_line_codes(customer: str | None, items: set[str] | list[str]) -> dict[str, str]:
    """Item -> its DİİB line code for ``customer`` from the item's Customer Items: the customer's
    row first, else the row of the customer's group (rows without a code are skipped)."""
    items = [item for item in items if item]
    if not customer or not items:
        return {}
    group = frappe.get_cached_value("Customer", customer, "customer_group")
    holders = {"customer_name": customer, **({"customer_group": group} if group else {})}
    rows = frappe.get_all(
        "Item Customer Detail",
        filters={"parenttype": "Item", "parent": ["in", items], LINE_CODE: ["is", "set"]},
        or_filters=holders,
        fields=["parent", "customer_name", LINE_CODE],
        order_by="idx asc",
    )
    codes: dict[str, str] = {}
    for row in sorted(rows, key=lambda r: r.customer_name != customer):  # the customer's own rows first
        code = (row.get(LINE_CODE) or "").strip()
        if code:
            codes.setdefault(row.parent, code)
    return codes


def fill_line_codes(doc: Document, method: str | None = None) -> None:
    """Every sales line's code is the item's line code for the customer, or none."""
    if doc.doctype not in SALES:
        return
    rows = doc.get("items") or []
    _party_type, customer = holder(doc)
    codes = customer_line_codes(customer, {row.item_code for row in rows})
    for row in rows:
        setattr(row, LINE_CODE, codes.get(row.item_code))


@frappe.whitelist()
def line_code_for(item_code: str, customer: str) -> str | None:
    """The item's DİİB line code for the customer, for the form (the server sets it again on save)."""
    if not item_code or not frappe.has_permission("Item", "read", item_code):
        return None
    return customer_line_codes(customer, [item_code]).get(item_code)
