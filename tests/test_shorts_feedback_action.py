import io
import json
from pathlib import Path
import unittest

import shorts_feedback_action as action

EXAMPLES = Path(__file__).resolve().parents[1] / "feedback" / "shorts"


class ManualFeedbackTests(unittest.TestCase):
    def test_all_manual_modes_and_seeded_ledger(self):
        for mode in ("recommend", "evaluate", "record"):
            with self.subTest(mode=mode):
                result = io.StringIO()
                action.review(mode, (EXAMPLES / f"example-{mode}.json").read_text(), stdout=result)
                data = json.loads(result.getvalue())
                self.assertFalse(data.get("applied", False))
                if mode == "recommend":
                    self.assertEqual(data["suggested_brief"]["id"], "b_actor_first_revision")
                if mode == "evaluate":
                    self.assertEqual(data["status"], "fixture_only")
                if mode == "record":
                    self.assertEqual(data["feedback"][-1]["source"], "fixture")

    def test_explicit_ledger_overrides_seed(self):
        envelope = json.loads((EXAMPLES / "example-recommend.json").read_text())
        envelope["ledger"] = {"schema_version": 1, "feedback": []}
        result = io.StringIO()
        action.review("recommend", json.dumps(envelope), stdout=result)
        self.assertEqual(json.loads(result.getvalue())["suggested_brief"]["id"], "a_pompeii_v1")

    def test_rejects_oversized_input_and_untrusted_strings_never_escape(self):
        result = io.StringIO()
        with self.assertRaisesRegex(ValueError, "16 KiB"):
            action.review("record", "é" * 8193, stdout=result)
        with self.assertRaisesRegex(ValueError, "invalid JSON"):
            action.review("record", "SENSITIVE-USER-TEXT", stdout=result)
        with self.assertRaisesRegex(ValueError, "^Invalid feedback envelope for this mode"):
            action.review("recommend", '{"reference":"SENSITIVE-USER-TEXT"}', stdout=result)
        self.assertEqual(result.getvalue(), "")
