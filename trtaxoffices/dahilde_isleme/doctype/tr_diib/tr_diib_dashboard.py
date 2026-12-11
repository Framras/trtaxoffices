# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

from frappe import _


def get_data() -> dict:
    """The sales and purchase documents whose lines name the permit (item field ``diib``)."""
    return {
        "fieldname": "diib",
        "transactions": [
            {"label": _("Satış"), "items": ["Quotation", "Sales Order", "Delivery Note", "Sales Invoice"]},
            {"label": _("Satın Alma"), "items": ["Purchase Order", "Purchase Receipt", "Purchase Invoice"]},
        ],
    }
