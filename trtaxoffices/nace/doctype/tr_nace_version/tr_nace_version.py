# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

"""A version of TÜİK's national NACE list, as trtaxoffices ships it (``trtaxoffices.nace``)."""

from __future__ import annotations

from frappe.model.document import Document


class TRNACEVersion(Document):
    # begin: auto-generated types
    # This code is auto-generated. Do not modify anything in this block.

    from typing import TYPE_CHECKING

    if TYPE_CHECKING:
        from frappe.types import DF

        is_current: DF.Check
        label: DF.Data
        predecessor: DF.Link | None
        tuik_id: DF.Int
        valid_from: DF.Date | None
        version_name: DF.Data
    # end: auto-generated types

    pass
