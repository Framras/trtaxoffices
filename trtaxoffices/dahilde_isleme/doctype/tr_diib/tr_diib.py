# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

"""Dahilde İşleme İzin Belgesi (DİİB): the header of a permit the Ministry of Trade issues to a
company, a customer or one of our own companies. Number and date are fixed once submitted; a wrong
one is cancelled and amended. Document lines name it (field ``diib``, see ``trtaxoffices.diib``)."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

# Holder type -> (name field, tax id field) of the holder's own DocType.
HOLDERS = {"Customer": ("customer_name", "tax_id"), "Company": ("company_name", "tax_id")}


class TRDIIB(Document):
    # begin: auto-generated types
    # This code is auto-generated. Do not modify anything in this block.

    from typing import TYPE_CHECKING

    if TYPE_CHECKING:
        from frappe.types import DF

        amended_from: DF.Link | None
        belge_no: DF.Data
        belge_tarihi: DF.Date
        party: DF.DynamicLink
        party_name: DF.Data | None
        party_type: DF.Literal["Customer", "Company"]
        tax_id: DF.Data | None
    # end: auto-generated types

    def validate(self) -> None:
        self.belge_no = (self.belge_no or "").strip()
        self.set_holder_details()
        self.validate_unique_number()

    def set_holder_details(self) -> None:
        """The holder's name and tax id, as they are when the permit is saved."""
        if self.party_type not in HOLDERS:
            frappe.throw(_("Hak Sahibi Türü Müşteri ya da Şirket olmalı."))
        name_field, tax_field = HOLDERS[self.party_type]
        holder = frappe.db.get_value(self.party_type, self.party, [name_field, tax_field], as_dict=True)
        if not holder:
            frappe.throw(_("{0} {1} bulunamadı.").format(_(self.party_type), self.party))
        self.party_name = holder.get(name_field)
        self.tax_id = holder.get(tax_field)

    def validate_unique_number(self) -> None:
        """One live permit per number and holder; a cancelled one may be amended under the same number."""
        same = frappe.db.get_value(
            "TR DIIB",
            {
                "belge_no": self.belge_no,
                "party_type": self.party_type,
                "party": self.party,
                "docstatus": ["<", 2],
                "name": ["!=", self.name or ""],
            },
        )
        if same:
            frappe.throw(_("{0} için {1} numaralı DİİB zaten kayıtlı: {2}.").format(self.party_name or self.party, self.belge_no, same))
