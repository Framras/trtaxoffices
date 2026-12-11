# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

"""Connections: a company's permits are the TR DIIB records whose holder type is Company.

The link itself (group "Dahilde İşleme") is a Document Link exported in ``custom/company.json``;
Customize Form cannot say that ``party`` is a Dynamic Link, so the holder type is declared here.
Customer's own dashboard already declares it (``party`` -> ``party_type``)."""

from __future__ import annotations


def company(data: dict) -> dict:
    data.setdefault("dynamic_links", {})["party"] = ["Company", "party_type"]
    return data
