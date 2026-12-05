"""Rebuild the shipped TR Tax Offices data from GİB's official tax office list.

Source: GİB "Defterdarlık ve Vergi Daireleri Listesi" (PDF), see README.md.

    pdftotext -layout DefterdarlikveVergiDaireleriListesi.pdf list.txt
    python -m trtaxoffices.gib_list list.txt <list date, e.g. 2026-06-18>

Writes:
- trtaxoffices/data/tr_tax_offices.json: every office in GİB's list plus every earlier record that
  is no longer in it ("standard_disabled": 1, with "merged_into" when GİB replaced it). Sites take
  it on migrate (trtaxoffices.tax_offices.sync); a user's "Disabled" is never changed. Records are
  never renamed or deleted:
  submitted invoices keep the office name they were issued with (Sales Invoice.vergi_dairesi is
  a Data copy of the record name).
- trtaxoffices/patches/data/replacements_<list date>.json: earlier record -> current record, for
  offices GİB renamed, recoded or converted (Malmüdürlüğü -> Vergi Dairesi Müdürlüğü in the same
  province with the same name). A patch repoints master data (Customer, Supplier, Lead, Company)
  to the current record.

Branches (Şube) carry no code and are not separate tax offices; they are left out.
Standard library only; run from the repository root.
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # repository root
DATA = ROOT / "trtaxoffices" / "data" / "tr_tax_offices.json"
PATCH_DATA = ROOT / "trtaxoffices" / "patches" / "data"

# "01 ADANA    Merkez (**) Ceyhan    01201   Ceyhan Vergi Dairesi Müdürlüğü"
LINE = re.compile(r"^\s*(\d\d) (.+?)\s{2,}(.*?)\s+(\d{5})\s+(\S.*?)\s*$")
# Offices GİB moved to a new code: earlier code -> current code.
CODE_CHANGES = {
    "34230": "34207",  # Büyük Mükellefler V.D. Başkanlığı -> Büyük Mükellefler V.D. Müdürlüğü
}
# Official suffix -> (TR Tax Office Type, suffix stripped from the name)
SUFFIXES = (
    ("Vergi Dairesi Müdürlüğü", "V.D."),
    ("Defterdarlığı (*)", "Defterdarlığı"),
)


def parse(text: str) -> dict[str, dict]:
    offices: dict[str, dict] = {}
    for line in text.splitlines():
        match = LINE.match(line)
        if not match:
            continue
        province_code, province, district, code, official = match.groups()
        for suffix, office_type in SUFFIXES:
            if official.endswith(suffix):
                name = official[: -len(suffix)].strip()
                break
        else:
            raise ValueError(f"Unknown office type: {line!r}")
        district = district.replace("Merkez (**)", "").strip() or "Merkez"
        offices[code] = {
            "province_code": province_code,
            "province_name": province.strip(),
            "district_name": district,
            "tax_office_code": code,
            "tax_office_name": name,
            "tax_office_type": office_type,
        }
    return offices


def docname(office: dict) -> str:
    # Same as the DocType's autoname: {tax_office_name} {tax_office_type} ({province_name})
    return f"{office['tax_office_name']} {office['tax_office_type']} ({office['province_name']})"


def db_key(name: str) -> str:
    """Approximates MariaDB's utf8mb4 *_ci collation: case- and accent-insensitive, so
    "İstiklâl V.D." and "İstiklal V.D." are the same primary key there."""
    decomposed = unicodedata.normalize("NFD", name)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold().rstrip()


def build(offices: dict[str, dict], previous: list[dict]) -> tuple[list[dict], dict]:
    """New data records and the earlier-record -> current-record replacements."""
    by_code = {}
    for p in previous:
        if p.get("standard_disabled"):
            continue
        code = str(p.get("tax_office_code") or "").zfill(5)
        by_code[CODE_CHANGES.get(code, code)] = p
    by_province_name = {
        (p["province_code"].zfill(2), p["tax_office_name"].casefold()): p
        for p in previous
        if p["tax_office_type"] == "Malmüd." and not p.get("standard_disabled")
    }
    # A record whose name the database already treats as equal is updated in place.
    existing = {db_key(p["name"]): p["name"] for p in previous}
    records = [
        {
            "name": existing.get(db_key(docname(office)), docname(office)),
            "country_name": "Turkey",
            **office,
            "standard_disabled": 0,
        }
        for office in offices.values()
    ]
    current = {r["name"] for r in records}
    replacements: dict[str, str] = {}
    for code, office in offices.items():
        old = by_code.get(code) or by_province_name.get(
            (office["province_code"], office["tax_office_name"].casefold())
        )
        if old is not None and old["name"] not in current and old["name"] not in replacements:
            replacements[old["name"]] = existing.get(db_key(docname(office)), docname(office))
    for old in previous:
        if old["name"] not in current:
            merged_into = replacements.get(old["name"]) or old.get("merged_into")
            records.append({**old, "standard_disabled": 1, **({"merged_into": merged_into} if merged_into else {})})
    keys = [db_key(r["name"]) for r in records]
    if len(keys) != len(set(keys)):
        raise ValueError("Two records share a database key; check the list for duplicates.")
    records.sort(key=lambda r: (r["province_code"].zfill(2), r["standard_disabled"], r["tax_office_code"] or "", r["name"]))
    return records, dict(sorted(replacements.items()))


def main(list_txt: str, list_date: str) -> None:
    offices = parse(Path(list_txt).read_text(encoding="utf-8"))
    previous = json.loads(DATA.read_text(encoding="utf-8"))
    records, replacements = build(offices, previous)
    DATA.write_text(json.dumps(records, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    PATCH_DATA.mkdir(parents=True, exist_ok=True)
    target = PATCH_DATA / f"replacements_{list_date.replace('-', '_')}.json"
    target.write_text(json.dumps(replacements, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    disabled = sum(r["standard_disabled"] for r in records)
    print(f"{len(offices)} offices from GİB, {disabled} records disabled, {len(replacements)} replacements")


if __name__ == "__main__":
    main(*sys.argv[1:3])
