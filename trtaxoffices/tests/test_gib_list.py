# Copyright (c) 2026, Framras AS-Izmir and contributors
# For license information, please see license.txt

from frappe.tests import UnitTestCase

from trtaxoffices.gib_list import build, parse

LIST = """
   01 ADANA        Merkez                     01250   Adana İhtisas Vergi Dairesi Müdürlüğü
   01 ADANA        Merkez (**) Pozantı        01256   Pozantı Vergi Dairesi Müdürlüğü
   26 ESKİŞEHİR    Merkez                     26250   Eskişehir Defterdarlığı (*)
   33 MERSİN       Merkez                     33250   İstiklal Vergi Dairesi Müdürlüğü
   34 İSTANBUL     Merkez                     34207   Büyük Mükellefler Vergi Dairesi Müdürlüğü
   02 ADIYAMAN              Gerger                    Gerger Şubesi
"""


def _old(name, code, office, office_type, province_code, province, standard_disabled=0):
	return {
		"name": name,
		"tax_office_code": code,
		"tax_office_name": office,
		"tax_office_type": office_type,
		"province_code": province_code,
		"province_name": province,
		"district_name": "Merkez",
		"country_name": "Turkey",
		"standard_disabled": standard_disabled,
	}


PREVIOUS = [
	_old("Adana İhtisas V.D. (ADANA)", "1250", "Adana İhtisas", "V.D.", "01", "ADANA"),
	_old("Pozantı Malmüd. (ADANA)", "1109", "Pozantı", "Malmüd.", "01", "ADANA"),
	_old("Feke Malmüd. (ADANA)", "1110", "Feke", "Malmüd.", "01", "ADANA"),
	_old("Eskişehir V.D.Baş. (ESKİŞEHİR)", "26250", "Eskişehir", "V.D.Baş.", "26", "ESKİŞEHİR"),
	_old("İstiklâl V.D. (MERSİN)", "33250", "İstiklâl", "V.D.", "33", "MERSİN"),
	_old("Büyük Mükellefler V.D.Baş. (İSTANBUL)", "34230", "Büyük Mükellefler", "V.D.Baş.", "34", "İSTANBUL"),
]


class TestGibList(UnitTestCase):
	def setUp(self):
		self.offices = parse(LIST)
		self.records, self.replacements = build(self.offices, PREVIOUS)
		self.by_name = {r["name"]: r for r in self.records}

	def test_parse_reads_coded_offices_only(self):
		self.assertEqual(sorted(self.offices), ["01250", "01256", "26250", "33250", "34207"])
		self.assertEqual(self.offices["01256"]["district_name"], "Pozantı")
		self.assertEqual(self.offices["26250"]["tax_office_type"], "Defterdarlığı")

	def test_unchanged_office_keeps_its_record(self):
		self.assertEqual(self.by_name["Adana İhtisas V.D. (ADANA)"]["tax_office_code"], "01250")
		self.assertNotIn("Adana İhtisas V.D. (ADANA)", self.replacements)

	def test_converted_malmudurlugu_is_replaced_not_renamed(self):
		self.assertEqual(self.replacements["Pozantı Malmüd. (ADANA)"], "Pozantı V.D. (ADANA)")
		self.assertEqual(self.by_name["Pozantı Malmüd. (ADANA)"]["standard_disabled"], 1)
		self.assertEqual(self.by_name["Pozantı Malmüd. (ADANA)"]["merged_into"], "Pozantı V.D. (ADANA)")
		self.assertEqual(self.by_name["Pozantı V.D. (ADANA)"]["standard_disabled"], 0)

	def test_recoded_office_is_replaced(self):
		self.assertEqual(
			self.replacements["Büyük Mükellefler V.D.Baş. (İSTANBUL)"], "Büyük Mükellefler V.D. (İSTANBUL)"
		)
		self.assertEqual(self.replacements["Eskişehir V.D.Baş. (ESKİŞEHİR)"], "Eskişehir Defterdarlığı (ESKİŞEHİR)")

	def test_closed_office_is_disabled_and_kept(self):
		self.assertEqual(self.by_name["Feke Malmüd. (ADANA)"]["standard_disabled"], 1)
		self.assertNotIn("merged_into", self.by_name["Feke Malmüd. (ADANA)"])
		self.assertNotIn("Feke Malmüd. (ADANA)", self.replacements)

	def test_no_record_carries_the_users_disabled(self):
		self.assertFalse([r["name"] for r in self.records if "disabled" in r])

	def test_accent_only_difference_updates_record_in_place(self):
		# MariaDB's *_ci collation treats both spellings as one primary key.
		record = self.by_name["İstiklâl V.D. (MERSİN)"]
		self.assertEqual((record["standard_disabled"], record["tax_office_name"]), (0, "İstiklal"))
		self.assertNotIn("İstiklal V.D. (MERSİN)", self.by_name)
		self.assertNotIn("İstiklâl V.D. (MERSİN)", self.replacements)
