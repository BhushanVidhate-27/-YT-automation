"""Regression checks for isolated private migration tests."""
import re
import unittest
from pathlib import Path


class MigrationWorkflowSafetyTests(unittest.TestCase):
    def test_drive_isolation_shell_and_private_guards(self):
        for code in ("hs", "es", "hl", "el"):
            with self.subTest(code=code):
                workflow = Path(".github/workflows", code + ".yml").read_text()
                self.assertNotRegex(workflow, r"(?m)^  schedule:")
                self.assertNotIn("          PY\n          PY", workflow)
                isolation = workflow.split("name: Isolate legacy test Drive output from production", 1)[1].split("      - name:", 1)[0]
                self.assertEqual(len(re.findall(r"(?m)^          PY$", isolation)), 1)
                self.assertIn("migration-test-" + code + "-", isolation)
                self.assertIn("inputs.legacy_test && !inputs.verify_channel", isolation)
                self.assertIn("migration_private_test.py " + code, workflow)
                self.assertIn("SHORTS_PUBLIC_UPLOAD: 'false'" if code in ("hs", "es") else "PUBLISH: 'false'", workflow)
                if code in ("hs", "es"):
                    self.assertIn("ENABLE_PAID_IMAGE_API: 'false'", workflow)
