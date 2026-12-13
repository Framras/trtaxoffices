# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

"""A permit's line (TR DIIB → Satırlar): its own line code and DİİB Tanım, valid for that permit
only and bound to no Item. TR DIIB checks the lines; document lines choose one through their
``diib_line`` field (trtaxoffices.dahilde_isleme.lines)."""

from __future__ import annotations

from frappe.model.document import Document


class TRDIIBLine(Document):
    # begin: auto-generated types
    # This code is auto-generated. Do not modify anything in this block.

    from typing import TYPE_CHECKING

    if TYPE_CHECKING:
        from frappe.types import DF

        gtip: DF.Data | None
        line_code: DF.Data
        parent: DF.Data
        parentfield: DF.Data
        parenttype: DF.Data
        qty: DF.Float
        tanim: DF.SmallText
        uom: DF.Link | None
    # end: auto-generated types

    pass
