# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

"""A code of the next NACE version that TÜİK's correspondence table gives for a code."""

from __future__ import annotations

from frappe.model.document import Document


class TRNACESuccessor(Document):
    # begin: auto-generated types
    # This code is auto-generated. Do not modify anything in this block.

    from typing import TYPE_CHECKING

    if TYPE_CHECKING:
        from frappe.types import DF

        parent: DF.Data
        parentfield: DF.Data
        parenttype: DF.Data
        successor: DF.Link | None
        successor_description: DF.SmallText | None
    # end: auto-generated types

    pass
