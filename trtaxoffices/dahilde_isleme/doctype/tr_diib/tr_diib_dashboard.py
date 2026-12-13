# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

from frappe import _


def get_data() -> dict:
    """The permit's own lines (TR DIIB Line), and the documents whose lines name the permit (item
    field ``diib``)."""
    return {
        "fieldname": "diib",
        "transactions": [
            {"label": _("DİİB Satırları"), "items": ["TR DIIB Line"]},
            {"label": _("Satış"), "items": ["Quotation", "Sales Order", "Delivery Note", "Sales Invoice"]},
            {"label": _("Satın Alma"), "items": ["Purchase Order", "Purchase Receipt", "Purchase Invoice"]},
            {"label": _("Stok"), "items": ["Stock Entry", "Material Request", "Pick List"]},
        ],
    }
