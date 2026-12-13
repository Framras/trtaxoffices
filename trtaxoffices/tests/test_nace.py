# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import UnitTestCase

from trtaxoffices import hooks
from trtaxoffices.nace import sync

SYNC = "trtaxoffices.nace.sync"


def _version(label="2026", current=1, predecessor=""):
    return {"label": label, "version_name": f"NACE {label}", "tuik_id": 1, "valid_from": "", "predecessor": predecessor, "current": current}


class TestShippedData(UnitTestCase):
    def test_one_current_version_the_last(self):
        versions = sync.shipped("versions.json")
        self.assertEqual([v["current"] for v in versions], [0] * (len(versions) - 1) + [1])
        labels = [v["label"] for v in versions]
        self.assertEqual(len(labels), len(set(labels)))
        for earlier, later in zip(versions, versions[1:]):  # each version follows the one before
            self.assertEqual(later["predecessor"], earlier["label"])

    def test_each_version_is_a_tree_of_unique_codes(self):
        for version in sync.shipped("versions.json"):
            with self.subTest(version=version["label"]):
                rows = sync.shipped(f"{version['label']}.json")
                codes = [r["code"] for r in rows]
                self.assertEqual(len(codes), len(set(codes)))
                self.assertEqual(len(rows), version["codes"])
                self.assertEqual({r["level"] for r in rows}, set(sync.LEVELS))
                for row in rows:
                    self.assertTrue(not row["parent"] or row["parent"] in codes, row)
                    if row["parent"]:  # usually one level up; TÜİK's national section Y holds sub-classes directly
                        parent = rows[codes.index(row["parent"])]
                        self.assertLess(parent["level"], row["level"], row)

    def test_correspondence_pairs(self):
        versions = sync.shipped("versions.json")
        for earlier, later in zip(versions, versions[1:]):
            pairs = sync.shipped(f"correspondence_{earlier['label']}_{later['label']}.json")
            self.assertTrue(pairs)
            self.assertTrue(all(len(p) == 2 and all(isinstance(c, str) and c for c in p) for p in pairs))


class TestSync(UnitTestCase):
    def test_new_codes_are_added_parents_first_and_closed_unless_current(self):
        rows = [
            {"code": "25", "parent": "C", "level": 2, "name": "Metal", "name_en": "Metal"},
            {"code": "C", "parent": "", "level": 1, "name": "İmalat", "name_en": ""},
        ]
        for current, closed in ((1, 0), (0, 1)):
            with self.subTest(current=current):
                docs = []

                def make(values):
                    doc = MagicMock()
                    doc.flags = frappe._dict()
                    docs.append((values, doc))
                    return doc

                with (
                    patch(f"{SYNC}.shipped", return_value=rows),
                    patch.object(frappe, "get_all", return_value=[]),
                    patch.object(frappe, "get_doc", side_effect=make),
                ):
                    sync._sync_codes(_version(current=current), "NACE 2026")
                self.assertEqual([v["code"] for v, _ in docs], ["C", "25"])
                values, doc = docs[1]
                self.assertEqual(
                    (values["level"], values["parent_nace"], values["title"], values["standard_disabled"]),
                    ("Bölüm", "2026:C", "25-Metal", closed),
                )
                self.assertEqual(doc.insert.call_args.kwargs["set_name"], "2026:25")

    def test_stored_codes_are_only_filled_and_closed_never_overwritten(self):
        rows = [{"code": "25", "parent": "C", "level": 2, "name": "New text", "name_en": "Metal"}]
        stored = frappe._dict(
            name="V3.0:25", standard_disabled=0, code="25", level="Bölüm", version="NACE V3.0", parent_nace="V3.0:C",
            description="Old text", description_en=None, title="25-Old text",
        )
        with (
            patch(f"{SYNC}.shipped", return_value=rows),
            patch.object(frappe, "get_all", return_value=[stored]),
            patch.object(frappe.db, "set_value") as set_value,
        ):
            sync._sync_codes(_version(label="V3.0", current=0), "NACE V3.0")
        set_value.assert_called_once_with(
            "TR NACE", "V3.0:25", {"description_en": "Metal", "standard_disabled": 1}, update_modified=False
        )

    def test_users_disabled_is_never_touched(self):
        self.assertNotIn("disabled", sync.FILLED)

    def test_successors_are_added_once_and_nothing_else(self):
        pairs = [["10.89.99", "10.89.07"], ["10.89.99", "10.89.99"], ["-", "46.89.00"], ["64.19.02", "64.19.02"]]
        codes = ["V3.0:10.89.99", "V3.0:46.89.00", "2026:10.89.07", "2026:10.89.99", "2026:46.89.00"]
        inserted = []

        def get_all(doctype, filters=None, **kwargs):
            if doctype == sync.SUCCESSOR:
                return [frappe._dict(parent="V3.0:10.89.99", successor="2026:10.89.99")]
            prefix = filters["name"][1].rstrip("%")
            return [c for c in codes if c.startswith(prefix)]

        def make(values):
            inserted.append(values)
            return MagicMock()

        with (
            patch(f"{SYNC}.shipped", return_value=pairs),
            patch.object(sync.DATA.__class__, "exists", return_value=True),
            patch.object(frappe, "get_all", side_effect=get_all),
            patch.object(frappe, "get_doc", side_effect=make),
        ):
            sync._sync_successors("V3.0", "2026")
        self.assertEqual(
            [(v["parent"], v["successor"], v["idx"]) for v in inserted], [("V3.0:10.89.99", "2026:10.89.07", 2)]
        )

    def test_versions_current_flag_is_ours(self):
        stored = [frappe._dict(name="NACE V3.0", label="V3.0", tuik_id=1, valid_from=None, predecessor=None, is_current=1)]
        with (
            patch.object(frappe, "get_all", return_value=stored),
            patch.object(frappe.db, "set_value") as set_value,
            patch.object(frappe, "get_doc") as get_doc,
        ):
            get_doc.return_value.name = "NACE 2026"
            names = sync._sync_versions([_version("V3.0", current=0), _version("2026", current=1, predecessor="V3.0")])
        set_value.assert_called_once_with("TR NACE Version", "NACE V3.0", {"is_current": 0}, update_modified=False)
        self.assertEqual(get_doc.call_args.args[0]["predecessor"], "NACE V3.0")
        self.assertEqual(names, {"V3.0": "NACE V3.0", "2026": "NACE 2026"})

    def test_search_offers_only_open_codes(self):
        with patch.object(frappe, "get_list", return_value=[]) as get_list:
            sync.search("TR NACE", "25", "name", 0, 20, {"level": "Bölüm"})
        self.assertEqual(get_list.call_args.kwargs["filters"], {"level": "Bölüm", "disabled": 0, "standard_disabled": 0})


class TestHooks(UnitTestCase):
    def test_sync_runs_in_a_background_job_after_migrate(self):
        for hook in (hooks.after_install, hooks.after_migrate):
            self.assertIn("trtaxoffices.nace.sync.enqueue", hook)
            self.assertNotIn("trtaxoffices.nace.sync.sync", hook)
        with patch.object(frappe, "enqueue") as enqueue:
            sync.enqueue()
        kwargs = enqueue.call_args.kwargs
        self.assertEqual(enqueue.call_args.args, ("trtaxoffices.nace.sync.sync",))
        self.assertEqual((kwargs["queue"], kwargs["job_id"], kwargs["deduplicate"], kwargs["enqueue_after_commit"]), ("long", sync.JOB_ID, True, True))
        self.assertEqual(hooks.standard_queries["TR NACE"], "trtaxoffices.nace.sync.search")


class TestMeta(UnitTestCase):
    def test_codes_are_never_created_or_deleted_by_hand(self):
        for doctype in ("TR NACE", "TR NACE Version"):
            with self.subTest(doctype=doctype):
                meta = frappe.get_meta(doctype)
                self.assertTrue(all(not p.create and not p.delete for p in meta.permissions))
        meta = frappe.get_meta("TR NACE")
        editable = [f.fieldname for f in meta.fields if f.fieldtype not in ("Section Break", "Column Break") and not f.read_only]
        self.assertEqual(editable, ["disabled"])

    def test_diib_sector_is_a_nace_division(self):
        self.assertEqual(frappe.get_meta("TR DIIB").get_field("sektor").options, "TR NACE")
        doc = frappe.get_doc({"doctype": "TR DIIB", "sektor": "2026:25.11"})
        with patch.object(frappe.db, "get_value", return_value="Sınıf"), self.assertRaises(frappe.ValidationError):
            doc.validate_sector()
        with patch.object(frappe.db, "get_value", return_value="Bölüm"):
            doc.validate_sector()



class TestManual(UnitTestCase):
    def test_page_is_in_the_help_menu_and_for_erpnext_users_only(self):
        from pathlib import Path

        from trtaxoffices import manual

        routes = [item["route"] for item in hooks.standard_help_items]
        self.assertEqual(routes, ["/kilavuz/diib"])
        self.assertTrue((Path(frappe.get_app_path("trtaxoffices")) / "www" / "kilavuz" / "diib.md").exists())
        with patch.object(frappe, "get_cached_value", return_value="Website User"):
            self.assertRaises(frappe.PermissionError, manual.get_context, frappe._dict(path="kilavuz/diib"))
