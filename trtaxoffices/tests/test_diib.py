# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

import json
from pathlib import Path
from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from trtaxoffices import hooks
from trtaxoffices.dahilde_isleme import dashboards, lines

CUSTOM_DIR = Path(__file__).resolve().parents[1] / "dahilde_isleme" / "custom"
ITEM_TABLES = (
    "Quotation Item",
    "Sales Order Item",
    "Delivery Note Item",
    "Sales Invoice Item",
    "Purchase Order Item",
    "Purchase Receipt Item",
    "Purchase Invoice Item",
)


def _custom(doctype: str) -> dict:
    return json.loads((CUSTOM_DIR / (doctype.lower().replace(" ", "_") + ".json")).read_text())


def _permit(**values):
    doc = frappe.get_doc({"doctype": "TR DIIB", "belge_no": " 2026/D1-00001 ", "belge_tarihi": "2026-12-01", **values})
    doc.name = "DIIB-2026-0001"
    return doc


class TestTRDIIB(UnitTestCase):
    def test_holder_details_come_from_the_holder(self):
        doc = _permit(party_type="Company", party="Our Company")
        with (
            patch.object(frappe.db, "get_value", side_effect=[frappe._dict(company_name="Our Co", tax_id="123"), None]) as get_value,
        ):
            doc.validate()
        self.assertEqual((doc.party_name, doc.tax_id, doc.belge_no), ("Our Co", "123", "2026/D1-00001"))
        self.assertEqual(get_value.call_args_list[0].args[:3], ("Company", "Our Company", ["company_name", "tax_id"]))

    def test_unknown_holder_is_refused(self):
        doc = _permit(party_type="Customer", party="Nobody")
        with patch.object(frappe.db, "get_value", return_value=None), self.assertRaises(frappe.ValidationError):
            doc.validate()

    def test_same_number_for_the_same_holder_is_refused(self):
        doc = _permit(party_type="Customer", party="C1")
        with (
            patch.object(frappe.db, "get_value", side_effect=[frappe._dict(customer_name="C One", tax_id="1"), "DIIB-2026-0007"]) as get_value,
            self.assertRaises(frappe.ValidationError),
        ):
            doc.validate()
        filters = get_value.call_args_list[1].args[1]
        self.assertEqual(
            (filters["belge_no"], filters["party_type"], filters["party"], filters["docstatus"]),
            ("2026/D1-00001", "Customer", "C1", ["<", 2]),
        )

    def test_meta(self):
        meta = frappe.get_meta("TR DIIB")
        self.assertTrue(meta.is_submittable)
        self.assertEqual(meta.get_field("party").fieldtype, "Dynamic Link")
        self.assertEqual(meta.get_field("party_type").options.split("\n"), ["Customer", "Company"])


class TestConnections(UnitTestCase):
    def test_customer_and_company_link_their_permits(self):
        for doctype in ("Customer", "Company"):
            with self.subTest(doctype=doctype):
                (link,) = _custom(doctype)["links"]
                self.assertEqual((link["link_doctype"], link["link_fieldname"], link["parent"]), ("TR DIIB", "party", doctype))

    def test_company_declares_the_holder_type(self):
        self.assertEqual(dashboards.company({})["dynamic_links"], {"party": ["Company", "party_type"]})
        self.assertEqual(hooks.override_doctype_dashboards["Company"], "trtaxoffices.dahilde_isleme.dashboards.company")


class TestLines(UnitTestCase):
    def test_every_item_table_has_both_fields(self):
        for doctype in ITEM_TABLES:
            with self.subTest(doctype=doctype):
                fields = {f["fieldname"]: f for f in _custom(doctype)["custom_fields"]}
                self.assertEqual(fields["diib"]["options"], "TR DIIB")
                self.assertEqual(fields["gib_diib_line_code"]["length"], 11)
                self.assertTrue(all(f["module"] == "Dahilde Isleme" for f in fields.values()))
        (tanim,) = _custom("Item Customer Detail")["custom_fields"]
        self.assertEqual(tanim["fieldname"], "diib_tanim")

    def test_every_parent_is_checked(self):
        parents = {t.removesuffix(" Item") for t in ITEM_TABLES}
        self.assertEqual(set(hooks.doc_events), parents)
        self.assertEqual(set(hooks.doctype_js), parents)

    def test_holder(self):
        cases = (
            (frappe._dict(doctype="Sales Invoice", customer="C1", company="Co"), ("Customer", "C1")),
            (frappe._dict(doctype="Purchase Order", supplier="S1", company="Co"), ("Company", "Co")),
            (frappe._dict(doctype="Quotation", quotation_to="Customer", party_name="C1"), ("Customer", "C1")),
            (frappe._dict(doctype="Quotation", quotation_to="Lead", party_name="L1"), ("Customer", None)),
        )
        for doc, expected in cases:
            with self.subTest(doctype=doc.doctype):
                self.assertEqual(lines.holder(doc), expected)

    def _check(self, doc, permits):
        with patch.object(frappe, "get_all", return_value=[frappe._dict(p) for p in permits]):
            lines.validate_lines(doc)

    def test_lines(self):
        permit = {"name": "D1", "belge_no": "2026/1", "party_type": "Customer", "party": "C1", "docstatus": 1}
        doc = frappe._dict(doctype="Sales Invoice", customer="C1", items=[frappe._dict(idx=1, diib="D1"), frappe._dict(idx=2)])
        self._check(doc, [permit])  # the customer's own submitted permit
        for case, changed in (
            ("another customer's", {"party": "C2"}),
            ("a company's", {"party_type": "Company", "party": "C1"}),
            ("a draft", {"docstatus": 0}),
        ):
            with self.subTest(case=case), self.assertRaises(frappe.ValidationError):
                self._check(doc, [{**permit, **changed}])
        purchase = frappe._dict(doctype="Purchase Invoice", company="Co", items=[frappe._dict(idx=1, diib="D1")])
        self._check(purchase, [{**permit, "party_type": "Company", "party": "Co"}])
        with self.assertRaises(frappe.ValidationError):
            self._check(purchase, [permit])

    def test_lines_without_permits_need_no_query(self):
        doc = frappe._dict(doctype="Sales Invoice", customer="C1", items=[frappe._dict(idx=1)])
        with patch.object(frappe, "get_all") as get_all:
            lines.validate_lines(doc)
        get_all.assert_not_called()
