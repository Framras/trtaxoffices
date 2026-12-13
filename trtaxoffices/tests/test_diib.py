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
                self.assertEqual(fields["gib_diib_line_code"]["length"], 11)
                if ITEM_TABLES[doctype] in lines.SALES:  # only from the item: always read-only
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

    def test_lines_without_permits_need_no_query(self):
        doc = frappe._dict(doctype="Sales Invoice", customer="C1", items=[frappe._dict(idx=1)])
        with patch.object(frappe, "get_all") as get_all:
            lines.validate_lines(doc)
        get_all.assert_not_called()


class TestPermitLines(UnitTestCase):
    """A permit's own lines (TR DIIB Line): a unique 11-digit code each, an item on one line only."""

    def _line(self, code="26.2.06176.013", items=("I1", "I2")):
        return frappe.get_doc({
            "doctype": "TR DIIB Line", "diib": "D1", "line_code": code, "tanim": "T", "items": [{"item": item} for item in items],
        })

    def _validate(self, line, other_code=None, taken=()):
        def get_all(doctype, filters=None, fields=None, **kwargs):
            if doctype == lines.PERMIT_LINE_ITEM:
                return [frappe._dict(item=item, parent="L9") for item in taken]
            if kwargs.get("as_list"):
                return [("L9", "26206176099")]
            return ["L9"]

        with (
            patch.object(frappe.db, "get_value", side_effect=lambda dt, *a, **k: 1 if dt == "TR DIIB" else other_code),
            patch.object(frappe, "get_all", side_effect=get_all),
        ):
            line.validate()

    def test_codes_are_stored_without_dots(self):
        line = self._line()
        self._validate(line)
        self.assertEqual(line.line_code, "26206176013")

    def test_refused(self):
        for case, line, kwargs in (
            ("not 11 digits", self._line(code="2620617601"), {}),
            ("same code on the permit", self._line(), {"other_code": "L9"}),
            ("item twice on the line", self._line(items=("I1", "I1")), {}),
            ("item on another line", self._line(), {"taken": ("I2",)}),
        ):
            with self.subTest(case=case), self.assertRaises(frappe.ValidationError):
                self._validate(line, **kwargs)

    def test_a_cancelled_permits_lines_are_closed(self):
        line = self._line()
        with patch.object(frappe.db, "get_value", return_value=2), self.assertRaises(frappe.ValidationError):
            line.validate_permit()

    def test_meta(self):
        meta = frappe.get_meta("TR DIIB Line")
        self.assertFalse(meta.istable or meta.is_submittable)
        self.assertEqual((meta.get_field("diib").options, meta.get_field("items").fieldtype), ("TR DIIB", "Table MultiSelect"))
        self.assertEqual(frappe.get_meta("TR DIIB Line Item").get_field("item").options, "Item")
        self.assertIn("TR DIIB Line", frappe.get_meta("TR DIIB").get_dashboard_data().transactions[0]["items"])


class TestLineFromPermit(UnitTestCase):
    """A document line gets the code and Tanım of its permit's line for its item."""

    LINE = frappe._dict(line_code="12345678901", tanim="Tampon")

    def _fill(self, doc, found):
        with patch.object(lines, "permit_lines", return_value=found) as permit_lines:
            lines.fill_line_codes(doc)
        return permit_lines.call_args.args[0]

    def test_sales_lines_only_from_the_permit(self):
        doc = frappe._dict(doctype="Sales Invoice", customer="C1", items=[
            frappe._dict(item_code="I1", diib="D1", gib_diib_line_code="99999999999"),  # typed or imported: replaced
            frappe._dict(item_code="I1", gib_diib_line_code="12345678901", diib_tanim="X"),  # no DİİB: cleared
            frappe._dict(item_code="I2", diib="D1", gib_diib_line_code="55555555555"),  # the permit has no line for it
        ])
        asked = self._fill(doc, {("D1", "I1"): self.LINE})
        self.assertEqual(asked, {("D1", "I1"), (None, "I1"), ("D1", "I2")})
        self.assertEqual([(r.gib_diib_line_code, r.diib_tanim) for r in doc["items"]], [
            ("12345678901", "Tampon"), (None, None), (None, None),
        ])

    def test_purchase_and_stock_lines_keep_a_typed_or_received_code(self):
        for doctype, table in (("Purchase Invoice", "items"), ("Stock Entry", "items"), ("Pick List", "locations")):
            with self.subTest(doctype=doctype):
                rows = [
                    frappe._dict(item_code="I1", diib="D1", gib_diib_line_code="99999999999"),  # the permit's wins
                    frappe._dict(item_code="I2", diib="D1", gib_diib_line_code="55555555555"),  # not listed: kept
                    frappe._dict(item_code="I1", diib="D1", gib_diib_line_code="77777777777", gib_diib_line_code_fixed=1),
                ]
                self._fill(frappe._dict(doctype=doctype, company="Co", **{table: rows}), {("D1", "I1"): self.LINE})
                self.assertEqual([(r.gib_diib_line_code, r.diib_tanim) for r in rows], [
                    ("12345678901", "Tampon"), ("55555555555", None), ("77777777777", "Tampon"),
                ])

    def test_permit_lines_reads_only_the_named_permits(self):
        def get_all(doctype, filters=None, fields=None, **kwargs):
            if doctype == lines.PERMIT_LINE_ITEM:
                return [frappe._dict(parent="L1", item="I1"), frappe._dict(parent="L2", item="I1"), frappe._dict(parent="L3", item="I2")]
            return [frappe._dict(name="L1", diib="D1", **self.LINE), frappe._dict(name="L2", diib="D2", line_code="2", tanim="")]

        with patch.object(frappe, "get_all", side_effect=get_all):
            found = lines.permit_lines({("D1", "I1"), ("D1", "I2"), (None, "I1"), ("D1", None)})
        self.assertEqual(found, {("D1", "I1"): frappe._dict(name="L1", diib="D1", **self.LINE)})
        self.assertEqual(lines.permit_lines({(None, "I1")}), {})
