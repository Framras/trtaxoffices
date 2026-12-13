# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

"""A permit's line: its own line code and DİİB Tanım, and the items of ours it holds for.

Each line is a document of its own, linked to its permit (a table inside a table row is not kept by
Frappe), so it can list several items and stays editable while the permit is open (2006/12 Md.19).
Document lines that name the permit read it through trtaxoffices.dahilde_isleme.lines."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

from trtaxoffices.dahilde_isleme.lines import LINE_CODE_LENGTH, PERMIT_LINE, PERMIT_LINE_ITEM


class TRDIIBLine(Document):
    def validate(self) -> None:
        self.validate_permit()
        self.validate_code()
        self.validate_items()

    def validate_permit(self) -> None:
        if frappe.db.get_value("TR DIIB", self.diib, "docstatus") == 2:
            frappe.throw(_("{0} iptal edilmiş; satırı değiştirilemez.").format(self.diib))

    def validate_code(self) -> None:
        """11 digits (stored without dots), once per permit."""
        self.line_code = (self.line_code or "").replace(".", "").replace(" ", "")
        if len(self.line_code) != LINE_CODE_LENGTH or not self.line_code.isdigit():
            frappe.throw(_("Satır Kodu 11 rakam olmalı: {0}.").format(self.line_code))
        other = frappe.db.get_value(
            PERMIT_LINE, {"diib": self.diib, "line_code": self.line_code, "name": ["!=", self.name or ""]}
        )
        if other:
            frappe.throw(_("{0} Satır Kodu bu DİİB'de zaten var: {1}.").format(self.line_code, other))

    def validate_items(self) -> None:
        """An item is on one line of a permit, so a document line finds exactly one code for it."""
        items = [row.item for row in self.get("items") or []]
        twice = {item for item in items if items.count(item) > 1}
        if twice:
            frappe.throw(_("Aynı kalem iki kez seçilmiş: {0}.").format(", ".join(sorted(twice))))
        if not items:
            return
        siblings = frappe.get_all(PERMIT_LINE, filters={"diib": self.diib, "name": ["!=", self.name or ""]}, pluck="name")
        taken = frappe.get_all(
            PERMIT_LINE_ITEM,
            filters={"parenttype": PERMIT_LINE, "parent": ["in", siblings or [""]], "item": ["in", items]},
            fields=["item", "parent"],
        )
        if taken:
            codes = dict(frappe.get_all(PERMIT_LINE, filters={"name": ["in", [t.parent for t in taken]]}, fields=["name", "line_code"], as_list=True))
            frappe.throw(
                _("Bu DİİB'de başka satırda olan kalemler: {0}. Bir kalem bir DİİB'de yalnız bir satırda olabilir.").format(
                    ", ".join(f"{t.item} ({codes.get(t.parent, t.parent)})" for t in taken)
                )
            )
