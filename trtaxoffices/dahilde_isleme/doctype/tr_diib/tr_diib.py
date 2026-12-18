# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

"""Dahilde İşleme İzin Belgesi (DİİB): the header of a permit the Ministry of Trade issues to a
company, a customer or one of our own companies, with its own lines (``lines``, TR DIIB Line). Number
and date are fixed once submitted; a wrong one is cancelled and amended. The lines stay editable
until the permit is closed (2006/12 Md.19). Document lines name the permit (field ``diib``) and one
of its lines (``diib_line``), see ``trtaxoffices.dahilde_isleme.lines``."""

from __future__ import annotations

import re

import frappe
from frappe import _
from frappe.contacts.doctype.address.address import get_default_address, render_address
from frappe.model.document import Document
from frappe.utils import flt

from trtaxoffices.dahilde_isleme import lines as document_lines
from trtaxoffices.nace.sync import CODE as NACE
from trtaxoffices.nace.sync import DIVISION  # Sektör: a NACE division, as the Ministry's list prints it

# Holder type -> (name field, tax id field) of the holder's own DocType.
HOLDERS = {"Customer": ("customer_name", "tax_id"), "Company": ("company_name", "tax_id")}
# The holder's tax office (trtaxoffices' custom field on Customer and Company).
TAX_OFFICE = "vergi_dairesi"
# The number of a permit, 2026/D1-06176: its year and serial are in every line code (26.2.06176.013).
PERMIT_NUMBER = re.compile(r"^20(\d{2})/\w+-(\d{1,5})$")
# Forecast amounts: a permit issued to one of our own companies only.
FORECASTS = ("ongorulen_ihracat", "ongorulen_ithalat")


class TRDIIB(Document):
    # begin: auto-generated types
    # This code is auto-generated. Do not modify anything in this block.

    from typing import TYPE_CHECKING

    if TYPE_CHECKING:
        from frappe.types import DF

        from trtaxoffices.dahilde_isleme.doctype.tr_diib_line.tr_diib_line import TRDIIBLine

        address: DF.Link | None
        address_display: DF.TextEditor | None
        amended_from: DF.Link | None
        belge_no: DF.Data
        belge_tarihi: DF.Date
        currency: DF.Link | None
        lines: DF.Table[TRDIIBLine]
        ongorulen_ihracat: DF.Currency
        ongorulen_ithalat: DF.Currency
        party: DF.DynamicLink
        party_name: DF.Data | None
        party_type: DF.Literal["Customer", "Company"]
        sektor: DF.Link | None
        tax_id: DF.Data | None
        vergi_dairesi: DF.Link | None
    # end: auto-generated types

    def validate(self) -> None:
        self.belge_no = (self.belge_no or "").strip()
        self.set_holder_details()
        self.set_address()
        self.validate_sector()
        self.validate_forecasts()
        self.validate_unique_number()
        self.validate_lines()

    def before_update_after_submit(self) -> None:
        """Only the lines change after submit (Md.19): they are checked as on save."""
        self.validate_lines()

    def validate_lines(self) -> None:
        """Each line's code is 11 digits, stored without dots, once per permit. A line that document
        lines name (``diib_line``) cannot be removed: they would name a line that no longer exists."""
        seen: dict[str, int] = {}
        for line in self.get("lines") or []:
            line.line_code = (line.line_code or "").replace(".", "").replace(" ", "")
            if len(line.line_code) != document_lines.LINE_CODE_LENGTH or not line.line_code.isdigit():
                frappe.throw(_("Satır {0}: Satır Kodu 11 rakam olmalı: {1}.").format(line.idx, line.line_code))
            if line.line_code in seen:
                frappe.throw(
                    _("Satır {0}: {1} Satır Kodu bu DİİB'de {2}. satırda zaten var.").format(
                        line.idx, line.line_code, seen[line.line_code]
                    )
                )
            seen[line.line_code] = line.idx
        self.warn_codes_of_another_permit()
        before = self.get_doc_before_save()
        if not before:
            return
        kept = {line.name for line in self.get("lines") or []}
        removed = {line.name: line.line_code for line in before.get("lines") or [] if line.name not in kept}
        used = document_lines.lines_in_use(list(removed))
        if used:
            frappe.throw(
                _("Belge satırlarında kullanılan DİİB satırları silinemez: {0}.").format(
                    "; ".join(f"{removed[name]} ({', '.join(docs)})" for name, docs in sorted(used.items()))
                )
            )

    def warn_codes_of_another_permit(self) -> None:
        """A line code holds the year and serial of its permit: one copied from another permit is said,
        not refused. A permit number written another way is not compared."""
        number = PERMIT_NUMBER.match(self.belge_no or "")
        if not number:
            return
        year, serial = number[1], number[2].zfill(5)
        other = [line for line in self.get("lines") or [] if (line.line_code[:2], line.line_code[3:8]) != (year, serial)]
        if other:
            frappe.msgprint(
                _("{0} numaralı DİİB'in satır kodlarında {1} ve {2} bulunur; şu satırların kodu başka bir DİİB'e ait görünüyor: {3}.").format(
                    frappe.utils.escape_html(self.belge_no), year, serial,
                    ", ".join(f"{line.idx} ({document_lines.dotted_line_code(line.line_code)})" for line in other),
                ),
                title=_("DİİB Satır Kodu"),
                indicator="orange",
            )

    def set_holder_details(self) -> None:
        """The holder's name, tax office and tax id, as they are when the permit is saved."""
        if self.party_type not in HOLDERS:
            frappe.throw(_("Hak Sahibi Türü Müşteri ya da Şirket olmalı."))
        name_field, tax_field = HOLDERS[self.party_type]
        holder = frappe.db.get_value(self.party_type, self.party, [name_field, TAX_OFFICE, tax_field], as_dict=True)
        if not holder:
            frappe.throw(_("{0} {1} bulunamadı.").format(_(self.party_type), self.party))
        self.party_name = holder.get(name_field)
        self.vergi_dairesi = holder.get(TAX_OFFICE)
        self.tax_id = holder.get(tax_field)

    def set_address(self) -> None:
        """One of the holder's addresses; its primary one when none is chosen."""
        if self.address and not frappe.db.exists(
            "Dynamic Link",
            {"parenttype": "Address", "parent": self.address, "link_doctype": self.party_type, "link_name": self.party},
        ):
            frappe.throw(_("{0} adresi {1} hak sahibine ait değil.").format(self.address, self.party_name or self.party))
        self.address = self.address or get_default_address(self.party_type, self.party)
        self.address_display = render_address(self.address, check_permissions=False) if self.address else None

    def validate_sector(self) -> None:
        """The sector is a NACE division (the version it was chosen from is kept)."""
        if self.sektor and frappe.db.get_value(NACE, self.sektor, "level") != DIVISION:
            frappe.throw(_("Sektör bir NACE bölümü (2 haneli kod) olmalı: {0}.").format(self.sektor))

    def validate_forecasts(self) -> None:
        """Forecast export and import are asked of our own company's permit only."""
        if self.party_type != "Company":
            for fieldname in FORECASTS:
                self.set(fieldname, 0)
            return
        for fieldname in FORECASTS:
            if flt(self.get(fieldname)) <= 0:
                frappe.throw(_("{0} girilmeli.").format(_(self.meta.get_label(fieldname))))

    def validate_unique_number(self) -> None:
        """One live permit per number; a cancelled one may be amended under the same number."""
        same = frappe.db.get_value(
            "TR DIIB",
            {"belge_no": self.belge_no, "docstatus": ["<", 2], "name": ["!=", self.name or ""]},
        )
        if same:
            frappe.throw(_("{0} numaralı DİİB zaten kayıtlı: {1}.").format(self.belge_no, same))
