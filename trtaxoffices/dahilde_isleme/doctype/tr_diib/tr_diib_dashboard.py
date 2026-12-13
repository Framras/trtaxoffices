# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

from frappe import _


def get_data() -> dict:
    """The documents whose lines name the permit (item field ``diib``); the permit's own lines are
    its table ``lines``."""
    return {
        "fieldname": "diib",
        "transactions": [
            {"label": _("Satış"), "items": ["Quotation", "Sales Order", "Delivery Note", "Sales Invoice"]},
            {"label": _("Satın Alma"), "items": ["Purchase Order", "Purchase Receipt", "Purchase Invoice"]},
            {"label": _("Stok"), "items": ["Stock Entry", "Material Request", "Pick List"]},
        ],
    }
