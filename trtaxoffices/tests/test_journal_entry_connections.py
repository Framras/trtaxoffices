# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

"""Journal Entries in the Connections of Customer and Supplier (Document Links in ``custom/``)."""

import frappe
from frappe.desk.notifications import get_open_count
from frappe.tests import IntegrationTestCase


class TestJournalEntryConnections(IntegrationTestCase):
    def test_journal_entry_is_in_payments(self):
        for party_type in ("Customer", "Supplier"):
            with self.subTest(party_type=party_type):
                data = frappe.get_meta(party_type).get_dashboard_data()
                payments = next(group for group in data.transactions if group.get("label") == "Payments")
                self.assertIn("Journal Entry", payments["items"])
                self.assertEqual(data.non_standard_fieldnames["Journal Entry"], "party")

    def test_count_is_the_party_journal_entries(self):
        for party_type in ("Customer", "Supplier"):
            with self.subTest(party_type=party_type):
                row = frappe.get_all(
                    "Journal Entry Account",
                    filters={"party_type": party_type, "party": ["is", "set"], "docstatus": ["<", 2]},
                    fields=["party"],
                    limit=1,
                )
                if not row:
                    continue
                party = row[0].party
                expected = len(
                    frappe.get_all(
                        "Journal Entry Account",
                        filters={"party_type": party_type, "party": party},
                        pluck="parent",
                        distinct=True,
                    )
                )
                counts = get_open_count(party_type, party)["count"]["external_links_found"]
                found = next(c for c in counts if c["doctype"] == "Journal Entry")
                self.assertEqual(found["count"], min(expected, 100))
