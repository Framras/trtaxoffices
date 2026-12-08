# Copyright (c) 2026, Framras AS-Izmir and contributors
# For license information, please see license.txt

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import UnitTestCase

from trtaxoffices import hooks, tax_offices

APP = Path(__file__).resolve().parents[1]


def office(name, code, standard_disabled=0, merged_into=None, **values):
	return {
		"name": name,
		"tax_office_code": code,
		"tax_office_name": name.split(" ")[0],
		"tax_office_type": "V.D.",
		"province_code": "35",
		"province_name": "İZMİR",
		"district_name": "Merkez",
		"country_name": "Turkey",
		"standard_disabled": standard_disabled,
		**({"merged_into": merged_into} if merged_into else {}),
		**values,
	}


class TestSync(UnitTestCase):
	def run_sync(self, data, stored):
		"""Sync ``data`` onto ``stored`` offices; return (set_value calls, inserted names)."""
		inserted = []

		def get_doc(values):
			doc = MagicMock(**values)
			doc.insert.side_effect = lambda **kwargs: inserted.append(kwargs["set_name"])
			return doc

		with (
			patch.object(tax_offices, "_sync_types"),
			patch.object(tax_offices, "move_parties"),
			patch.object(tax_offices, "shipped", side_effect=lambda file: data if file == "tr_tax_offices.json" else []),
			patch.object(tax_offices.frappe, "get_all", return_value=[frappe._dict(row) for row in stored]),
			patch.object(tax_offices.frappe, "get_doc", side_effect=get_doc),
			patch.object(tax_offices.frappe.db, "set_value") as set_value,
		):
			tax_offices.sync()
		return [(c.args[1], c.args[2], *c.args[3:]) for c in set_value.call_args_list], inserted

	def test_an_update_closes_and_merges_but_never_touches_disabled(self):
		stored = [
			{**office("Eski V.D. (İZMİR)", "35100"), "merged_into": None},
			{**office("Yeni V.D. (İZMİR)", "35200"), "merged_into": None},
		]
		data = [office("Eski V.D. (İZMİR)", "35100", 1, "Yeni V.D. (İZMİR)"), office("Yeni V.D. (İZMİR)", "35200")]
		calls, inserted = self.run_sync(data, stored)
		self.assertEqual(inserted, [])
		self.assertIn(("Eski V.D. (İZMİR)", {"standard_disabled": 1}), calls)
		self.assertIn(("Eski V.D. (İZMİR)", "merged_into", "Yeni V.D. (İZMİR)"), calls)
		for call in calls:
			self.assertNotIn("disabled", call[1] if isinstance(call[1], dict) else [call[1]])

	def test_reopened_by_us_and_unchanged_offices(self):
		stored = [{**office("Açık V.D. (İZMİR)", "35300", 1), "merged_into": None}, {**office("Aynı V.D. (İZMİR)", "35400"), "merged_into": None}]
		calls, _inserted = self.run_sync([office("Açık V.D. (İZMİR)", "35300"), office("Aynı V.D. (İZMİR)", "35400")], stored)
		self.assertEqual(calls, [("Açık V.D. (İZMİR)", {"standard_disabled": 0})])

	def test_empty_fields_are_filled_users_values_kept(self):
		stored = [{**office("Dolu V.D. (İZMİR)", "35500", district_name="", province_name="Kullanıcının"), "merged_into": None}]
		calls, _inserted = self.run_sync([office("Dolu V.D. (İZMİR)", "35500")], stored)
		self.assertEqual(calls, [("Dolu V.D. (İZMİR)", {"district_name": "Merkez"})])

	def test_new_office_is_added_with_its_name_and_accents_match_stored(self):
		stored = [{**office("İstiklâl V.D. (MERSİN)", "33250"), "merged_into": None}]
		data = [office("İstiklal V.D. (MERSİN)", "33250"), office("Yeni V.D. (İZMİR)", "35600")]
		calls, inserted = self.run_sync(data, stored)
		self.assertEqual(inserted, ["Yeni V.D. (İZMİR)"])  # İstiklal is the stored İstiklâl, as in MariaDB
		self.assertEqual(calls, [])


class TestMoveParties(UnitTestCase):
	MERGED = {"Eski V.D.": "Ara V.D.", "Ara V.D.": "Yeni V.D.", "Döngü A": "Döngü B", "Döngü B": "Döngü A"}

	def run_move(self, parties):
		"""Move ``parties`` ({(doctype, field): [office, ...]}); return the updates (doctype, old, new)."""
		updates = []

		def get_all(doctype, filters=None, **kwargs):
			if doctype == tax_offices.OFFICE:
				return [list(pair) for pair in self.MERGED.items()]
			field = next(iter(filters))
			return [office for office in parties[(doctype, field)] if office in filters[field][1]]

		class Query:
			def __init__(self, table):
				self.doctype = table._table_name.removeprefix("tab")

			def set(self, field, value):
				self.new = value
				return self

			def where(self, condition):
				self.condition = str(condition)
				return self

			def run(self):
				old = next(o for o in self.MERGED if f"'{o}'" in self.condition)
				updates.append((self.doctype, old, self.new))

		Query.MERGED = self.MERGED
		with (
			patch.object(tax_offices, "party_links", return_value=sorted(parties)),
			patch.object(tax_offices.frappe, "get_all", side_effect=get_all),
			patch.object(tax_offices.frappe.qb, "update", side_effect=Query),
		):
			tax_offices.move_parties()
		return sorted(updates)

	def test_parties_on_a_merged_office_move_to_the_last_office_of_the_chain(self):
		parties = {("Customer", "vergi_dairesi"): ["Eski V.D.", "Ara V.D.", "Yeni V.D.", "Başka V.D."], ("Supplier", "vergi_dairesi"): ["Eski V.D."]}
		self.assertEqual(
			self.run_move(parties),
			[("Customer", "Ara V.D.", "Yeni V.D."), ("Customer", "Eski V.D.", "Yeni V.D."), ("Supplier", "Eski V.D.", "Yeni V.D.")],
		)

	def test_a_loop_in_the_data_moves_nothing(self):
		self.assertEqual(self.run_move({("Lead", "vergi_dairesi"): ["Döngü A"]}), [])

	def test_parties_are_the_non_submittable_links_but_not_the_office_itself(self):
		fields = [frappe._dict(dt=dt, fieldname=f) for dt, f in (("Customer", "vergi_dairesi"), ("Sales Invoice", "vergi_dairesi"), ("TR Tax Offices", "merged_into"), ("Sales Invoice Item", "vergi_dairesi"))]
		metas = {"Customer": (0, 0), "Sales Invoice": (1, 0), "TR Tax Offices": (0, 0), "Sales Invoice Item": (0, 1)}
		with (
			patch.object(tax_offices.frappe, "get_all", side_effect=lambda doctype, **kwargs: fields if doctype == "DocField" else []),
			patch.object(tax_offices.frappe, "get_meta", side_effect=lambda dt: frappe._dict(is_submittable=metas[dt][0], istable=metas[dt][1])),
		):
			self.assertEqual(tax_offices.party_links(), [("Customer", "vergi_dairesi")])

	def test_sync_moves_the_parties(self):
		with (
			patch.object(tax_offices, "_sync_types"),
			patch.object(tax_offices, "shipped", return_value=[]),
			patch.object(tax_offices.frappe, "get_all", return_value=[]),
			patch.object(tax_offices, "move_parties") as move,
		):
			tax_offices.sync()
		move.assert_called_once_with()


class TestShipping(UnitTestCase):
	def test_offices_are_not_fixtures(self):
		self.assertFalse(getattr(hooks, "fixtures", None))
		self.assertFalse(list((APP / "fixtures").glob("*.json")) if (APP / "fixtures").exists() else [])
		self.assertEqual(hooks.after_migrate, "trtaxoffices.tax_offices.sync")
		self.assertEqual(hooks.after_install, "trtaxoffices.tax_offices.sync")

	def test_data_carries_only_our_flags(self):
		rows = json.loads((APP / "data" / "tr_tax_offices.json").read_text(encoding="utf-8"))
		names = {row["name"] for row in rows}
		self.assertFalse([row["name"] for row in rows if "disabled" in row])
		self.assertFalse([row["merged_into"] for row in rows if row.get("merged_into") and row["merged_into"] not in names])
		self.assertTrue(all(row["standard_disabled"] for row in rows if row.get("merged_into")))

	def test_country_is_the_sites_country_of_code_tr_whatever_its_name(self):
		for name in ("Türkiye", "Turkey"):
			with patch.object(tax_offices.frappe.db, "get_value", return_value=name) as get_value:
				rows = tax_offices.shipped("tr_tax_office_type.json") + tax_offices.shipped("tr_tax_offices.json")[:3]
			get_value.assert_called_with("Country", {"code": "tr"}, "name")
			self.assertEqual({row["country_name"] for row in rows if "country_name" in row}, {name})

	def test_search_offers_only_open_offices(self):
		with patch.object(tax_offices.frappe, "get_list", return_value=[]) as get_list:
			tax_offices.search("TR Tax Offices", "izmir", "name", 0, 20, {})
		filters = get_list.call_args.kwargs["filters"]
		self.assertEqual((filters["disabled"], filters["standard_disabled"]), (0, 0))


class TestTypesAndConversion(UnitTestCase):
	def test_office_types_are_only_added(self):
		types = [{"name": "V.D.", "tax_office_type": "VERGİ DAİRESİ"}, {"name": "Yeni", "tax_office_type": "Yeni Tür"}]
		with (
			patch.object(tax_offices, "shipped", return_value=types),
			patch.object(tax_offices.frappe, "get_all", return_value=["V.D."]),
			patch.object(tax_offices.frappe, "get_doc") as get_doc,
		):
			tax_offices._sync_types()
		get_doc.assert_called_once_with({"doctype": "TR Tax Office Type", "tax_office_type": "Yeni Tür"})
		get_doc.return_value.insert.assert_called_once_with(ignore_permissions=True, set_name="Yeni")

	def test_conversion_clears_disabled_only_on_offices_we_close(self):
		from trtaxoffices.patches.v16 import disabled_is_the_users as conversion

		data = [office("Kapalı V.D. (İZMİR)", "1", 1), office("Açık V.D. (İZMİR)", "2")]
		with (
			patch.object(conversion, "sync"),
			patch.object(conversion, "shipped", return_value=data),
			patch.object(conversion.frappe.qb, "update") as update,
		):
			conversion.execute()
		query = str(update.return_value.set.return_value.where.call_args.args[0])
		self.assertIn("Kapalı V.D. (İZMİR)", query)
		self.assertNotIn("Açık V.D. (İZMİR)", query)
		update.return_value.set.assert_called_once()
