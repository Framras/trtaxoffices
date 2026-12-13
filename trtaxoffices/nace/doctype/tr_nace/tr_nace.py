# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

"""One code of one NACE version. Records come only from the shipped data (``trtaxoffices.nace``);
users may only set "Devre Dışı"."""

from __future__ import annotations

from frappe.model.document import Document


class TRNACE(Document):
    # begin: auto-generated types
    # This code is auto-generated. Do not modify anything in this block.

    from typing import TYPE_CHECKING

    if TYPE_CHECKING:
        from frappe.types import DF

        from trtaxoffices.nace.doctype.tr_nace_successor.tr_nace_successor import TRNACESuccessor

        code: DF.Data
        description: DF.SmallText | None
        description_en: DF.SmallText | None
        disabled: DF.Check
        level: DF.Literal["Kısım", "Bölüm", "Grup", "Sınıf", "Alt Sınıf"]
        parent_nace: DF.Link | None
        standard_disabled: DF.Check
        successors: DF.Table[TRNACESuccessor]
        title: DF.Data | None
        version: DF.Link | None
    # end: auto-generated types

    pass
