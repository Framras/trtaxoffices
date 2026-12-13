# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

"""User manual: Markdown pages under ``www/kilavuz``, opened from ERPNext's Help menu (hook
``standard_help_items``). Other apps' pages under /kilavuz/ (trebelge's) are listed beside them."""

from __future__ import annotations

import frappe
from frappe import _

ROUTE = "/kilavuz/"


def get_context(context) -> None:
    """For ERPNext users only; guests and portal users are refused."""
    if frappe.get_cached_value("User", frappe.session.user, "user_type") != "System User":
        frappe.throw(_("Kılavuzu görmek için ERPNext'e giriş yapın."), frappe.PermissionError)
    context.base_template = "templates/doc.html"  # Frappe's documentation layout, with a table of contents
    context.sidebar_items = [
        {"title": item["item_label"], "route": item["route"]}
        for item in frappe.get_hooks("standard_help_items")
        if (item.get("route") or "").startswith(ROUTE)
    ]
    context.title = next((i["title"] for i in context.sidebar_items if i["route"] == f"/{context.path}"), None)
