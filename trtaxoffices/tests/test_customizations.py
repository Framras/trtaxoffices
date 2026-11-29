# Copyright (c) 2026, Framras AS-Izmir and Contributors
# See license.txt

import json
from pathlib import Path

from frappe.tests import UnitTestCase

CUSTOM_DIR = Path(__file__).resolve().parents[1] / "trtaxoffices" / "custom"


class TestCustomizations(UnitTestCase):
    def test_no_property_setters_on_standard_doctypes(self):
        """trtaxoffices adds fields only; how a site shows or requires standard fields is the site's choice."""
        files = sorted(CUSTOM_DIR.glob("*.json"))
        self.assertTrue(files)
        for path in files:
            with self.subTest(file=path.name):
                self.assertEqual(json.loads(path.read_text()).get("property_setters") or [], [])
