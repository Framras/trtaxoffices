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
                if doctype.removesuffix(" Item") in lines.SALES:  # only from the item: always read-only
                    self.assertEqual(fields["gib_diib_line_code"]["read_only"], 1)
                    self.assertNotIn(lines.LINE_CODE_FIXED, fields)
                else:  # read-only when a received e-Fatura gave it
                    self.assertEqual(fields["gib_diib_line_code"]["read_only_depends_on"], f"eval:doc.{lines.LINE_CODE_FIXED}")
                    fixed = fields[lines.LINE_CODE_FIXED]
                    self.assertEqual((fixed["fieldtype"], fixed["hidden"], fixed["read_only"]), ("Check", 1, 1))
                self.assertTrue(all(f["module"] == "Dahilde Isleme" for f in fields.values()))
        tanim, code = _custom("Item Customer Detail")["custom_fields"]
        self.assertEqual(tanim["fieldname"], "diib_tanim")
        self.assertEqual((code["fieldname"], code["length"], code["insert_after"]), (lines.LINE_CODE, 11, "diib_tanim"))

    def test_every_parent_is_checked(self):
        parents = {t.removesuffix(" Item") for t in ITEM_TABLES}
        self.assertEqual(set(hooks.doc_events), parents)
        for events in hooks.doc_events.values():  # the code is filled before the lines are checked
            self.assertEqual(
                events["validate"],
                ["trtaxoffices.dahilde_isleme.lines.fill_line_codes", "trtaxoffices.dahilde_isleme.lines.validate_lines"],
            )
        self.assertEqual(set(hooks.doctype_js), parents)

    def test_dotted_line_code(self):
        self.assertEqual(lines.dotted_line_code("26206176013"), "26.2.06176.013")
        self.assertEqual(lines.dotted_line_code(" 26206176013 "), "26.2.06176.013")
        for other in ("123", "2620617601X", None):
            with self.subTest(code=other):
                self.assertEqual(lines.dotted_line_code(other), (other or "").strip())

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


class TestLineCodeFromItem(UnitTestCase):
    """The line code from the item's Customer Items: the customer's row, else its group's."""

    ITEM = "_Test DIIB Item"

    def setUp(self):
        frappe.db.savepoint("test_line_code")
        self.addCleanup(frappe.db.rollback, save_point="test_line_code")
        group = patch.object(frappe, "get_cached_value", side_effect=lambda dt, name, f: "_Test Group" if name != "_Test No Group" else None)
        group.start()
        self.addCleanup(group.stop)

    def _row(self, idx, code, customer=None, group=None, item=None):
        frappe.get_doc({
            "doctype": "Item Customer Detail", "parenttype": "Item", "parentfield": "customer_items",
            "parent": item or self.ITEM, "idx": idx, "customer_name": customer, "customer_group": group,
            "ref_code": f"R{idx}", lines.LINE_CODE: code,
        }).db_insert()

    def test_customer_before_group(self):
        self._row(1, "11111111111", group="_Test Group")
        self._row(2, "22222222222", customer="_Test C1")
        self._row(3, "33333333333", customer="_Test C2")
        self.assertEqual(lines.customer_line_codes("_Test C1", [self.ITEM]), {self.ITEM: "22222222222"})
        self.assertEqual(lines.customer_line_codes("_Test C3", [self.ITEM]), {self.ITEM: "11111111111"})

    def test_no_code_and_no_group_give_nothing(self):
        self._row(1, None, customer="_Test C1")
        self._row(2, "33333333333", customer="_Test C2")
        self._row(3, "44444444444")  # neither customer nor group: never matches a customer without a group
        self.assertEqual(lines.customer_line_codes("_Test C1", [self.ITEM]), {})
        self.assertEqual(lines.customer_line_codes("_Test No Group", [self.ITEM]), {})
        self.assertEqual(lines.customer_line_codes(None, [self.ITEM]), {})

    def _fill(self, doc, codes):
        with patch.object(lines, "customer_line_codes", return_value=codes):
            lines.fill_line_codes(doc)

    def test_sales_lines_get_only_the_items_code(self):
        doc = frappe._dict(doctype="Sales Invoice", customer="C1", items=[
            frappe._dict(item_code="I1", diib="D1", gib_diib_line_code="99999999999"),  # typed or imported: replaced
            frappe._dict(item_code="I1", gib_diib_line_code=None),  # no DİİB on the line: still the item's code
            frappe._dict(item_code="I2", diib="D1", gib_diib_line_code="55555555555"),  # the item gives none: cleared
        ])
        self._fill(doc, {"I1": "12345678901"})
        self.assertEqual([r.gib_diib_line_code for r in doc["items"]], ["12345678901", "12345678901", None])

    def test_purchase_lines_are_left_alone(self):
        row = frappe._dict(item_code="I1", diib="D1", gib_diib_line_code="12345678901", gib_diib_line_code_fixed=1)
        self._fill(frappe._dict(doctype="Purchase Invoice", company="Co", items=[row]), {})
        self.assertEqual((row.gib_diib_line_code, row.gib_diib_line_code_fixed), ("12345678901", 1))
