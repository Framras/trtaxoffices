# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

import json
from pathlib import Path
from unittest.mock import patch

import frappe
from frappe.tests import UnitTestCase

from trtaxoffices import hooks
from trtaxoffices.dahilde_isleme import dashboards, lines

CONTROLLER = "trtaxoffices.dahilde_isleme.doctype.tr_diib.tr_diib"
CUSTOM_DIR = Path(__file__).resolve().parents[1] / "dahilde_isleme" / "custom"
# Item table -> its parent document.
ITEM_TABLES = {
    "Quotation Item": "Quotation",
    "Sales Order Item": "Sales Order",
    "Delivery Note Item": "Delivery Note",
    "Sales Invoice Item": "Sales Invoice",
    "Purchase Order Item": "Purchase Order",
    "Purchase Receipt Item": "Purchase Receipt",
    "Purchase Invoice Item": "Purchase Invoice",
    "Stock Entry Detail": "Stock Entry",
    "Material Request Item": "Material Request",
    "Pick List Item": "Pick List",
}


def _custom(doctype: str) -> dict:
    return json.loads((CUSTOM_DIR / (doctype.lower().replace(" ", "_") + ".json")).read_text())


def _permit(**values):
    doc = frappe.get_doc({"doctype": "TR DIIB", "belge_no": " 2026/D1-00001 ", "belge_tarihi": "2026-12-01", **values})
    doc.name = "DIIB-2026-0001"
    return doc


class TestTRDIIB(UnitTestCase):
    def setUp(self):
        # The holder has no address unless a test gives one.
        self.default_address = patch(f"{CONTROLLER}.get_default_address", return_value=None).start()
        self.addCleanup(patch.stopall)

    def test_holder_details_come_from_the_holder(self):
        doc = _permit(party_type="Company", party="Our Company", ongorulen_ihracat=100, ongorulen_ithalat=50)
        holder = frappe._dict(company_name="Our Co", vergi_dairesi="Karşıyaka", tax_id="123")
        with patch.object(frappe.db, "get_value", side_effect=[holder, None]) as get_value:
            doc.validate()
        self.assertEqual((doc.party_name, doc.vergi_dairesi, doc.tax_id, doc.belge_no), ("Our Co", "Karşıyaka", "123", "2026/D1-00001"))
        self.assertEqual(get_value.call_args_list[0].args[:3], ("Company", "Our Company", ["company_name", "vergi_dairesi", "tax_id"]))

    def test_unknown_holder_is_refused(self):
        doc = _permit(party_type="Customer", party="Nobody")
        with patch.object(frappe.db, "get_value", return_value=None), self.assertRaises(frappe.ValidationError):
            doc.validate()

    def test_holders_primary_address_is_filled(self):
        self.default_address.return_value = "C1-Fatura"
        doc = _permit(party_type="Customer", party="C1")
        with (
            patch.object(frappe.db, "get_value", side_effect=[frappe._dict(customer_name="C One"), None]),
            patch(f"{CONTROLLER}.render_address", return_value="Adres satırı") as render,
        ):
            doc.validate()
        self.default_address.assert_called_once_with("Customer", "C1")
        render.assert_called_once_with("C1-Fatura", check_permissions=False)
        self.assertEqual((doc.address, doc.address_display), ("C1-Fatura", "Adres satırı"))

    def test_address_of_another_holder_is_refused(self):
        doc = _permit(party_type="Customer", party="C1", address="C2-Fatura")
        with (
            patch.object(frappe.db, "get_value", return_value=frappe._dict(customer_name="C One")),
            patch.object(frappe.db, "exists", return_value=None) as exists,
            self.assertRaises(frappe.ValidationError),
        ):
            doc.validate()
        self.assertEqual(
            exists.call_args.args[1],
            {"parenttype": "Address", "parent": "C2-Fatura", "link_doctype": "Customer", "link_name": "C1"},
        )

    def test_company_permit_needs_both_forecasts(self):
        for values in ({}, {"ongorulen_ihracat": 100}, {"ongorulen_ithalat": 50}):
            with self.subTest(values=values):
                doc = _permit(party_type="Company", party="Our Company", **values)
                with patch.object(frappe.db, "get_value", return_value=frappe._dict(company_name="Our Co")), self.assertRaises(frappe.ValidationError):
                    doc.validate()

    def test_customer_permit_has_no_forecasts(self):
        doc = _permit(party_type="Customer", party="C1", ongorulen_ihracat=100, ongorulen_ithalat=50)
        with patch.object(frappe.db, "get_value", side_effect=[frappe._dict(customer_name="C One"), None]):
            doc.validate()
        self.assertEqual((doc.ongorulen_ihracat, doc.ongorulen_ithalat), (0, 0))

    def test_same_number_is_refused_for_any_holder(self):
        doc = _permit(party_type="Customer", party="C1")
        with (
            patch.object(frappe.db, "get_value", side_effect=[frappe._dict(customer_name="C One", tax_id="1"), "DIIB-2026-0007"]) as get_value,
            self.assertRaises(frappe.ValidationError),
        ):
            doc.validate()
        self.assertEqual(
            get_value.call_args_list[1].args[1],
            {"belge_no": "2026/D1-00001", "docstatus": ["<", 2], "name": ["!=", "DIIB-2026-0001"]},
        )

    def test_meta(self):
        meta = frappe.get_meta("TR DIIB")
        self.assertTrue(meta.is_submittable)
        self.assertEqual(meta.get_field("party").fieldtype, "Dynamic Link")
        self.assertEqual(meta.get_field("party_type").options.split("\n"), ["Customer", "Company"])
        self.assertEqual(meta.get_field("vergi_dairesi").options, "TR Tax Offices")
        self.assertEqual(meta.get_field("address").options, "Address")
        self.assertEqual(meta.get_field("currency").default, "USD")
        for fieldname in ("ongorulen_ihracat", "ongorulen_ithalat"):
            field = meta.get_field(fieldname)
            self.assertEqual((field.fieldtype, field.options), ("Currency", "currency"))
            self.assertEqual((field.depends_on, field.mandatory_depends_on), ('eval:doc.party_type=="Company"',) * 2)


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
                # the permit's own line, chosen after the permit; no Item decides it
                self.assertEqual((fields[lines.PERMIT_LINE_FIELD]["options"], fields[lines.PERMIT_LINE_FIELD]["insert_after"]), ("TR DIIB Line", "diib"))
                self.assertEqual(fields["gib_diib_line_code"]["length"], 11)
                self.assertEqual(lines.SELLER_FIELD in fields, ITEM_TABLES[doctype] in lines.SALES)
                if ITEM_TABLES[doctype] in lines.SALES:  # only from the item: always read-only
                    self.assertEqual((fields[lines.SELLER_FIELD]["options"], fields[lines.SELLER_LINE_FIELD]["options"]), ("TR DIIB", "TR DIIB Line"))
                    seller_code = fields[lines.SELLER_LINE_CODE]
                    self.assertEqual((seller_code["length"], seller_code["read_only"]), (11, 1))
                    self.assertEqual(fields["gib_diib_line_code"]["read_only"], 1)
                    self.assertNotIn(lines.LINE_CODE_FIXED, fields)
                elif ITEM_TABLES[doctype] in lines.STOCK:  # optional and typed: no e-Fatura gives it
                    self.assertFalse(fields["gib_diib_line_code"].get("read_only"))
                    self.assertFalse(fields["gib_diib_line_code"].get("read_only_depends_on"))
                    self.assertNotIn(lines.LINE_CODE_FIXED, fields)
                    self.assertFalse(fields["diib"].get("reqd"))
                else:  # read-only when a received e-Fatura gave it
                    self.assertEqual(fields["gib_diib_line_code"]["read_only_depends_on"], f"eval:doc.{lines.LINE_CODE_FIXED}")
                    fixed = fields[lines.LINE_CODE_FIXED]
                    self.assertEqual((fixed["fieldtype"], fixed["hidden"], fixed["read_only"]), ("Check", 1, 1))
                self.assertTrue(all(f["module"] == "Dahilde Isleme" for f in fields.values()))
                self.assertEqual((fields[lines.TANIM]["fieldtype"], fields[lines.TANIM]["read_only"]), ("Small Text", 1))
        # The definitions are the permit's, not the item's (patch diib_definitions_leave_the_item).
        self.assertFalse((CUSTOM_DIR / "item_customer_detail.json").exists())

    def test_every_parent_is_checked(self):
        parents = set(ITEM_TABLES.values())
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
        for stock in (  # any submitted permit, a customer's or our own; never a draft
            frappe._dict(doctype="Stock Entry", company="Co", items=[frappe._dict(idx=1, diib="D1")]),
            frappe._dict(doctype="Pick List", company="Co", locations=[frappe._dict(idx=1, diib="D1")]),
        ):
            with self.subTest(doctype=stock.doctype):
                self._check(stock, [permit])
                self._check(stock, [{**permit, "party_type": "Company", "party": "Co"}])
                with self.assertRaises(frappe.ValidationError):
                    self._check(stock, [{**permit, "docstatus": 0}])
        purchase = frappe._dict(doctype="Purchase Invoice", company="Co", items=[frappe._dict(idx=1, diib="D1")])
        self._check(purchase, [{**permit, "party_type": "Company", "party": "Co"}])
        with self.assertRaises(frappe.ValidationError):
            self._check(purchase, [permit])

    def test_the_sellers_permit_is_our_companys(self):
        buyer = {"name": "D1", "belge_no": "2026/1", "party_type": "Customer", "party": "C1", "docstatus": 1}
        ours = {"name": "S1", "belge_no": "2026/2", "party_type": "Company", "party": "Co", "docstatus": 1}
        doc = frappe._dict(doctype="Sales Invoice", customer="C1", company="Co", items=[frappe._dict(idx=1, diib="D1", seller_diib="S1")])
        self._check(doc, [buyer, ours])
        for changed in ({"party": "Co2"}, {"party_type": "Customer", "party": "C1"}, {"docstatus": 0}):
            with self.subTest(changed=changed), self.assertRaises(frappe.ValidationError):
                self._check(doc, [buyer, {**ours, **changed}])

    def test_lines_without_permits_need_no_query(self):
        doc = frappe._dict(doctype="Sales Invoice", customer="C1", items=[frappe._dict(idx=1)])
        with patch.object(frappe, "get_all") as get_all:
            lines.validate_lines(doc)
        get_all.assert_not_called()


class TestPermitLines(UnitTestCase):
    """A permit's own lines (TR DIIB → Satırlar): a unique 11-digit code each, bound to no Item."""

    def _permit(self, *codes, before=None):
        doc = _permit(party_type="Customer", party="C1", lines=[{"line_code": code, "tanim": "T"} for code in codes])
        for idx, line in enumerate(doc.lines, start=1):
            line.idx, line.name = idx, f"L{idx}"
        doc._doc_before_save = before
        return doc

    def test_codes_are_stored_without_dots(self):
        doc = self._permit("26.2.06176.013", "26206176014")
        doc.validate_lines()
        self.assertEqual([line.line_code for line in doc.lines], ["26206176013", "26206176014"])

    def test_refused(self):
        for case, codes in (("not 11 digits", ("2620617601",)), ("same code twice", ("26.2.06176.013", "26206176013"))):
            with self.subTest(case=case), self.assertRaises(frappe.ValidationError):
                self._permit(*codes).validate_lines()

    def test_lines_change_after_submit_and_are_checked(self):
        with patch.object(lines, "lines_in_use", return_value={}):
            with self.assertRaises(frappe.ValidationError):
                self._permit("1").before_update_after_submit()

    def test_a_line_in_use_is_not_removed(self):
        before = self._permit("26206176013", "26206176014")
        doc = self._permit("26206176013", before=before)
        with patch.object(lines, "lines_in_use", return_value={"L2": ["Sales Invoice SI-1"]}) as in_use, self.assertRaises(frappe.ValidationError):
            doc.validate_lines()
        in_use.assert_called_once_with(["L2"])
        with patch.object(lines, "lines_in_use", return_value={}):
            doc.validate_lines()  # unused: removed

    def test_meta(self):
        meta = frappe.get_meta("TR DIIB Line")
        self.assertTrue(meta.istable)
        self.assertFalse([f for f in meta.fields if f.options == "Item" or f.fieldtype in ("Table", "Table MultiSelect")])
        self.assertTrue(all(f.allow_on_submit for f in meta.fields if f.fieldtype not in ("Column Break", "Section Break")))
        table = frappe.get_meta("TR DIIB").get_field("lines")
        self.assertEqual((table.fieldtype, table.options, table.allow_on_submit), ("Table", "TR DIIB Line", 1))
        self.assertFalse(frappe.db.exists("DocType", "TR DIIB Line Item"))


class TestLineFromPermit(UnitTestCase):
    """A document line gets the code and Tanım of its permit's chosen line."""

    LINES = {"D1": [frappe._dict(name="L1", line_code="12345678901", tanim="Tampon"), frappe._dict(name="L2", line_code="12345678902", tanim="Conta")]}

    def _fill(self, doc):
        with patch.object(lines, "permit_lines", return_value=self.LINES) as permit_lines:
            lines.fill_line_codes(doc)
        return permit_lines.call_args.args[0]

    def test_sales_lines_only_from_the_chosen_line(self):
        doc = frappe._dict(doctype="Sales Invoice", customer="C1", items=[
            frappe._dict(item_code="I1", diib="D1", diib_line="L1", gib_diib_line_code="99999999999"),  # typed or imported: replaced
            frappe._dict(item_code="I1", diib_line="L1", gib_diib_line_code="12345678901", diib_tanim="X"),  # no DİİB: cleared
            frappe._dict(item_code="I1", diib="D1", gib_diib_line_code="12345678902"),  # no line chosen: a code chooses none
        ])
        self.assertEqual(self._fill(doc), {"D1", None})
        self.assertEqual([(r.diib_line, r.gib_diib_line_code, r.diib_tanim) for r in doc["items"]], [
            ("L1", "12345678901", "Tampon"), (None, None, None), (None, None, None),
        ])

    def test_the_same_item_takes_any_line(self):
        doc = frappe._dict(doctype="Sales Invoice", customer="C1", items=[
            frappe._dict(item_code="I1", diib="D1", diib_line="L1"), frappe._dict(item_code="I1", diib="D1", diib_line="L2"),
        ])
        self._fill(doc)
        self.assertEqual([r.gib_diib_line_code for r in doc["items"]], ["12345678901", "12345678902"])

    def test_a_line_of_another_permit_is_refused(self):
        doc = frappe._dict(doctype="Sales Invoice", customer="C1", items=[frappe._dict(idx=1, item_code="I1", diib="D1", diib_line="L9")])
        with self.assertRaises(frappe.ValidationError):
            self._fill(doc)

    def test_the_sellers_code_comes_only_from_our_permits_line(self):
        found = {**self.LINES, "S1": [frappe._dict(name="SL1", line_code="26203000001", tanim="Braket")]}
        doc = frappe._dict(doctype="Sales Invoice", customer="C1", items=[
            frappe._dict(diib="D1", diib_line="L1", seller_diib="S1", seller_diib_line="SL1", gib_seller_diib_line_code="99999999999"),
            frappe._dict(diib="D1", diib_line="L1", gib_seller_diib_line_code="99999999999"),  # typed: cleared
            frappe._dict(seller_diib="S1", seller_diib_line="SL1"),  # no customer's permit: no permit to permit
        ])
        with patch.object(lines, "permit_lines", return_value=found):
            lines.fill_line_codes(doc)
            self.assertEqual([(r.seller_diib, r.seller_diib_line, lines.seller_line_code(r)) for r in doc["items"]], [
                ("S1", "SL1", "26203000001"), (None, None, ""), (None, None, ""),
            ])
            self.assertEqual(doc["items"][0].gib_diib_line_code, "12345678901")
            doc["items"][0].seller_diib_line = "L1"  # the customer's line, not ours
            with self.assertRaises(frappe.ValidationError):
                lines.fill_line_codes(doc)

    def test_a_line_named_as_the_sellers_is_in_use(self):
        def get_all(table, filters, **kwargs):
            named = table == "Sales Invoice Item" and lines.SELLER_LINE_FIELD in filters
            return [frappe._dict(parent="SI-1", seller_diib_line="SL1")] if named else []

        with patch.object(lines, "item_tables", return_value=ITEM_TABLES), patch.object(frappe, "get_all", side_effect=get_all):
            self.assertEqual(list(lines.lines_in_use(["SL1"])), ["SL1"])

    def test_purchase_and_stock_lines_keep_a_typed_or_received_code(self):
        for doctype, table in (("Purchase Invoice", "items"), ("Stock Entry", "items"), ("Pick List", "locations")):
            with self.subTest(doctype=doctype):
                rows = [
                    frappe._dict(diib="D1", diib_line="L1", gib_diib_line_code="99999999999"),  # the chosen line's wins
                    frappe._dict(diib="D1", gib_diib_line_code="55555555555"),  # no such line: kept
                    frappe._dict(diib="D1", gib_diib_line_code="12345678902", gib_diib_line_code_fixed=1),  # received: chooses L2
                    frappe._dict(diib="D1", diib_line="L1", gib_diib_line_code="77777777777", gib_diib_line_code_fixed=1),
                ]
                self._fill(frappe._dict(doctype=doctype, company="Co", **{table: rows}))
                self.assertEqual([(r.diib_line, r.gib_diib_line_code, r.diib_tanim) for r in rows], [
                    ("L1", "12345678901", "Tampon"), (None, "55555555555", None), ("L2", "12345678902", "Conta"), ("L1", "77777777777", "Tampon"),
                ])

    def test_permit_lines_reads_only_the_named_permits(self):
        with patch.object(frappe, "get_all", return_value=[frappe._dict(parent="D1", **self.LINES["D1"][0])]) as get_all:
            found = lines.permit_lines({"D1", "D2", None})
        self.assertEqual(get_all.call_args.kwargs["filters"], {"parenttype": "TR DIIB", "parentfield": "lines", "parent": ["in", ["D1", "D2"]]})
        self.assertEqual([line.name for line in found["D1"]], ["L1"])
        self.assertEqual(found["D2"], [])
        self.assertEqual(lines.permit_lines({None}), {})

    def test_search_needs_a_readable_permit(self):
        with patch.object(frappe, "has_permission", return_value=False), patch.object(frappe, "get_all") as get_all:
            self.assertEqual(lines.search_lines("TR DIIB Line", "", "name", 0, 20, {"diib": "D1"}), [])
            self.assertEqual(lines.search_lines("TR DIIB Line", "", "name", 0, 20, {}), [])
        get_all.assert_not_called()
        with patch.object(frappe, "has_permission", return_value=True), patch.object(frappe, "get_all", return_value=[]) as get_all:
            lines.search_lines("TR DIIB Line", "26.2.06176.013", "name", 0, 20, '{"diib": "D1"}')
        self.assertEqual(get_all.call_args.kwargs["filters"]["parent"], "D1")
        self.assertIn(["line_code", "like", "%26206176013%"], get_all.call_args.kwargs["or_filters"])
