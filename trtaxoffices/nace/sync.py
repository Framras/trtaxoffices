# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

"""TÜİK's national NACE list on each site, version by version, without ever losing a code.

The data is ``trtaxoffices/data/nace/``, rebuilt from TÜİK by ``trtaxoffices.nace_list``. It is not a
fixture: Frappe imports fixtures over stored records on every migrate. ``sync`` runs in a background
job enqueued after install and after every migrate (never inside migrate):

- a version or a code not stored yet is added; each code of each version is its own record, named
  "<version label>:<code>" (e.g. "2026:25.11.06"), because TÜİK may give a code a new meaning;
- an empty field of a stored record is filled; a filled one is never overwritten (TÜİK's text stays
  as it was loaded);
- "Güncel" (``is_current``) and "Standart Dışı" (``standard_disabled``) are ours: only the current
  version's codes are offered, an earlier version's codes are Standart Dışı on every site;
- "Devre Dışı" (``disabled``) is the user's: never changed;
- TÜİK's correspondence from a version to the next is kept on each earlier code (``successors``).

Records are never renamed or deleted: documents keep the code they were saved with.
"""

from __future__ import annotations

import json
from pathlib import Path

import frappe

DATA = Path(__file__).resolve().parent.parent / "data" / "nace"
VERSION, CODE, SUCCESSOR = "TR NACE Version", "TR NACE", "TR NACE Successor"
LEVELS = {1: "Kısım", 2: "Bölüm", 3: "Grup", 4: "Sınıf", 5: "Alt Sınıf"}
DIVISION = LEVELS[2]
NONE = "-"  # TÜİK's "no counterpart" in a correspondence table
FILLED = ("code", "level", "version", "parent_nace", "description", "description_en", "title")
JOB_ID = "trtaxoffices-nace-sync"


def shipped(file: str) -> list:
    return json.loads((DATA / file).read_text(encoding="utf-8"))


def record_name(label: str, code: str) -> str:
    return f"{label}:{code}"


def enqueue() -> None:
    """after_install and after_migrate: the sync runs in a background job, not in migrate."""
    frappe.enqueue(
        "trtaxoffices.nace.sync.sync",
        queue="long",
        timeout=3600,
        job_id=JOB_ID,
        deduplicate=True,
        enqueue_after_commit=True,
    )


def sync() -> None:
    versions = shipped("versions.json")
    names = _sync_versions(versions)
    for version in versions:
        _sync_codes(version, names[version["label"]])
    labels = {v["label"]: v for v in versions}
    for version in versions:
        earlier = labels.get(version.get("predecessor") or "")
        if earlier:
            _sync_successors(earlier["label"], version["label"])


def _sync_versions(versions: list[dict]) -> dict[str, str]:
    """Add and fill versions; set which one is current. Label -> record name."""
    stored = {
        v.label: v
        for v in frappe.get_all(VERSION, fields=["name", "label", "tuik_id", "valid_from", "predecessor", "is_current"])
    }
    names: dict[str, str] = {}
    for version in versions:  # in order: a predecessor is stored before its successor
        predecessor = names.get(version.get("predecessor") or "")
        values = {
            "label": version["label"],
            "tuik_id": version.get("tuik_id"),
            "valid_from": version.get("valid_from") or None,
            "predecessor": predecessor,
        }
        current = int(version.get("current") or 0)
        row = stored.get(version["label"])
        if row is None:
            doc = frappe.get_doc({"doctype": VERSION, "version_name": version["version_name"], **values, "is_current": current})
            doc.insert(ignore_permissions=True)
            names[version["label"]] = doc.name
            continue
        names[version["label"]] = row.name
        changes = {f: v for f, v in values.items() if v and not row.get(f)}
        if int(row.is_current or 0) != current:
            changes["is_current"] = current
        if changes:
            frappe.db.set_value(VERSION, row.name, changes, update_modified=False)
    return names


def _sync_codes(version: dict, version_name: str) -> None:
    """Add and fill the version's codes; Standart Dışı unless the version is current."""
    label = version["label"]
    standard_disabled = 0 if int(version.get("current") or 0) else 1
    stored = {
        row.name: row
        for row in frappe.get_all(CODE, filters={"version": version_name}, fields=["name", "standard_disabled", *FILLED])
    }
    for row in sorted(shipped(f"{label}.json"), key=lambda r: (r["level"], r["code"])):  # parents first
        name = record_name(label, row["code"])
        values = {
            "code": row["code"],
            "level": LEVELS[int(row["level"])],
            "version": version_name,
            "parent_nace": record_name(label, row["parent"]) if row.get("parent") else None,
            "description": row.get("name") or None,
            "description_en": row.get("name_en") or None,
            "title": f"{row['code']}-{row.get('name') or ''}".rstrip("-"),
        }
        record = stored.get(name)
        if record is None:
            doc = frappe.get_doc({"doctype": CODE, **values, "standard_disabled": standard_disabled})
            doc.flags.ignore_links = True  # the parent is stored just before, in this same pass
            doc.insert(ignore_permissions=True, set_name=name)
            continue
        changes = {f: v for f, v in values.items() if v and not record.get(f)}
        if int(record.standard_disabled or 0) != standard_disabled:
            changes["standard_disabled"] = standard_disabled
        if changes:
            frappe.db.set_value(CODE, name, changes, update_modified=False)


def _sync_successors(earlier: str, later: str) -> None:
    """TÜİK's correspondence from ``earlier`` to ``later``, on each earlier code; nothing removed."""
    file = DATA / f"correspondence_{earlier}_{later}.json"
    if not file.exists():
        return
    codes = set(frappe.get_all(CODE, filters={"name": ["like", f"{earlier}:%"]}, pluck="name"))
    codes |= set(frappe.get_all(CODE, filters={"name": ["like", f"{later}:%"]}, pluck="name"))
    existing: dict[str, set[str]] = {}
    for row in frappe.get_all(
        SUCCESSOR, filters={"parenttype": CODE, "parent": ["like", f"{earlier}:%"]}, fields=["parent", "successor"]
    ):
        existing.setdefault(row.parent, set()).add(row.successor)
    for old, new in shipped(file.name):
        if NONE in (old, new):
            continue
        parent, successor = record_name(earlier, old), record_name(later, new)
        if parent not in codes or successor not in codes or successor in existing.get(parent, set()):
            continue
        idx = len(existing.setdefault(parent, set())) + 1
        frappe.get_doc(
            {
                "doctype": SUCCESSOR,
                "parent": parent,
                "parenttype": CODE,
                "parentfield": "successors",
                "idx": idx,
                "successor": successor,
            }
        ).db_insert()
        existing[parent].add(successor)


@frappe.whitelist()
@frappe.validate_and_sanitize_search_inputs
def search(
    doctype: str, txt: str, searchfield: str, start: int, page_len: int, filters: dict | None = None, as_dict: bool = False
) -> list:
    """Link search on TR NACE: only codes neither the user nor TÜİK closed (the current version)."""
    like = f"%{txt}%"
    return frappe.get_list(
        CODE,
        filters={**(filters if isinstance(filters, dict) else {}), "disabled": 0, "standard_disabled": 0},
        or_filters=[[field, "like", like] for field in ("code", "description")],
        fields=["name", "description"],
        order_by="code",
        limit_start=start,
        limit_page_length=page_len,
        as_list=not as_dict,
    )
