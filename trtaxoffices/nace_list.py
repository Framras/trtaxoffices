"""Rebuild the shipped NACE data from TÜİK's classification server (Sınıflama Sunucusu).

Source: TÜİK, "NACE Rev.2.1-Altılı [ULUSAL SINIFLAMA]" and its later yearly versions, read from the
server's public JSON service. The server's address is given on the command line, never stored here:

    python -m trtaxoffices.nace_list <server address> <TÜİK version id>=<label> ...

e.g. ``python -m trtaxoffices.nace_list <address> 1530=V3.0 1709=2026``: the versions in the order
they followed each other, the last one being the current one. The label names the version in record
names ("2026:25.11.06"); once shipped, a label never changes.

Writes, under trtaxoffices/data/nace/:
- versions.json: each version (label, TÜİK name and id, in-force date, predecessor, current);
- <label>.json: the version's codes (code, parent, level 1–5, Turkish and English name);
- correspondence_<from>_<to>.json: TÜİK's table from a version to the next one, pairs
  [old code, new code], "-" meaning none.
Sites take them in a background job after migrate (trtaxoffices.nace.sync). Rows are never removed
from these files: a version once shipped stays shipped, so its codes stay on every site.
Standard library only; run from the repository root.
"""

from __future__ import annotations

import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # repository root
DATA = ROOT / "trtaxoffices" / "data" / "nace"
NO_DATE = "0001-01-01"  # TÜİK's "no date"


def dump(rows: list) -> str:
    """One row per line: a later version's file then diffs row by row."""
    return "[\n" + ",\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n]\n"


def fetch(server: str, path: str, **params) -> object:
    url = f"{server.rstrip('/')}/{path}?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(url, timeout=120) as response:  # noqa: S310 (address given by the operator)
        return json.loads(response.read().decode("utf-8"))


def version_rows(raw: list[dict]) -> tuple[list[dict], list[str]]:
    """TÜİK's rows as shipped rows, each code once; with notes on what was left as TÜİK has it."""
    rows: dict[str, dict] = {}
    notes: list[str] = []
    for item in raw:
        code = (item.get("kod") or "").strip()
        row = {
            "code": code,
            "parent": (item.get("ust_kod") or "").strip(),
            "level": int(item["duzey"]),
            "name": (item.get("tanim") or "").strip(),
            "name_en": (item.get("tanim_en") or "").strip(),
        }
        if code in rows:
            if rows[code] != row:
                notes.append(f"{code}: listed twice with different data; the first one is kept")
            else:
                notes.append(f"{code}: listed twice")
            continue
        rows[code] = row
    for row in rows.values():
        if row["parent"] and row["parent"] not in rows:
            notes.append(f"{row['code']}: parent {row['parent']} is not in the version; left without a parent")
            row["parent"] = ""
    return sorted(rows.values(), key=lambda r: (r["level"], r["code"])), notes


def main(server: str, versions: list[tuple[int, str]]) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    shipped = []
    previous = None
    for tuik_id, label in versions:
        card = fetch(server, "Classifications/GetBilgiKarti", id=tuik_id)
        rows, notes = version_rows(fetch(server, "Classifications/GetSiniflamaSatir", surumId=tuik_id, seviye=1, kod=""))
        (DATA / f"{label}.json").write_text(dump(rows), encoding="utf-8")
        valid_from = (card.get("yururluktarihi") or "")[:10]
        shipped.append(
            {
                "label": label,
                "version_name": card["kisaad"],
                "tuik_id": tuik_id,
                "valid_from": "" if valid_from in ("", NO_DATE) else valid_from,
                "predecessor": previous["label"] if previous else "",
                "current": 0,
                "codes": len(rows),
            }
        )
        print(f"{label}: {card['kisaad']}, {len(rows)} codes")
        for note in notes:
            print(f"  {note}")
        previous = shipped[-1]
    shipped[-1]["current"] = 1

    tables = fetch(server, "CorrespondenceTab/GetDonusumList", guncel="N")
    ids = {v["tuik_id"]: v["label"] for v in shipped}
    for earlier, later in zip(shipped, shipped[1:]):
        table = next(
            (t for t in tables if t["KaynakSurumId"] == earlier["tuik_id"] and t["HedefSurumId"] == later["tuik_id"]), None
        )
        if not table:
            print(f"no TÜİK correspondence {earlier['label']} -> {later['label']}")
            continue
        pairs = sorted(
            {((p["KaynakKod"] or "").strip(), (p["HedefKod"] or "").strip()) for p in fetch(server, "CorrespondenceTab/GetDonusumDetayList", donusumId=table["Id"])}
        )
        name = f"correspondence_{ids[earlier['tuik_id']]}_{ids[later['tuik_id']]}.json"
        (DATA / name).write_text(dump([list(p) for p in pairs]), encoding="utf-8")
        print(f"{name}: {len(pairs)} pairs (TÜİK table {table['Id']})")
        known = {
            label: {r["code"] for r in json.loads((DATA / f"{label}.json").read_text(encoding="utf-8"))}
            for label in (earlier["label"], later["label"])
        }
        for old, new in pairs:
            if (old != "-" and old not in known[earlier["label"]]) or (new != "-" and new not in known[later["label"]]):
                print(f"  {old} -> {new}: a code not in its version; kept in the file, skipped on sites")

    (DATA / "versions.json").write_text(json.dumps(shipped, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    main(sys.argv[1], [(int(arg.split("=", 1)[0]), arg.split("=", 1)[1]) for arg in sys.argv[2:]])
