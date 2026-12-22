import copy
import io
import json
from pathlib import Path
import unittest

import shorts_feedback as loop

ROOT = Path(__file__).resolve().parents[1]
FEEDBACK = ROOT / "feedback" / "shorts"


def example(name):
    return json.loads((FEEDBACK / f"{name}.json").read_text(encoding="utf-8"))


class ShortsFeedbackTests(unittest.TestCase):
    def suggest(self, ledger, **overrides):
        case = example("example-recommend")
        return loop.recommend(ledger, case["candidates"],
                              language=overrides.get("language", "en"),
                              reference=overrides.get("reference", "roman-tree-style"))

    def test_rejection_changes_next_suggested_brief(self):
        baseline = self.suggest({"schema_version": 1, "feedback": []})
        result = self.suggest(example("ledger"))
        self.assertEqual(baseline["suggested_brief"]["id"], "a_pompeii_v1")
        self.assertEqual(result["suggested_brief"]["id"], "b_actor_first_revision")
        self.assertEqual(result["ranking"][1]["score"], -4)
        self.assertFalse(result["applied"])
        self.assertEqual(result, self.suggest(example("ledger")))

    def test_scope_and_fixture_are_not_leaked(self):
        ledger = example("ledger")
        row = example("example-record")["feedback"]
        revised = loop.record(ledger, row)
        self.assertEqual(self.suggest(ledger), self.suggest(revised))
        self.assertEqual(self.suggest(revised, reference="different-style")["guidance"], [])

    def test_owner_signal_updates_scores_only_where_it_applies(self):
        ledger = example("ledger")
        row = {**example("example-record")["feedback"], "source": "owner"}
        revised = loop.record(ledger, row)
        self.assertGreater(self.suggest(revised)["suggested_brief"]["score"],
                           self.suggest(ledger)["suggested_brief"]["score"])
        self.assertEqual(self.suggest(revised, language="hi"), self.suggest(ledger, language="hi"))
        with self.assertRaisesRegex(ValueError, "already exists"):
            loop.record(revised, row)

    def test_originality_guard_outranks_good_scores(self):
        case = example("example-recommend")
        case["candidates"]["candidates"][1]["guards"]["original_script"] = False
        result = loop.recommend(example("ledger"), case["candidates"], language="en", reference="roman-tree-style")
        self.assertEqual(result["suggested_brief"]["id"], "a_pompeii_v1")
        self.assertEqual(result["ranking"][1]["guard_failures"], ["original_script"])

    def test_fixtures_cannot_receive_live_consideration(self):
        case = example("example-evaluate")
        result = loop.evaluate(**case, approval={"id": "demo", "decision": "approved"})
        self.assertEqual(result["status"], "fixture_only")
        self.assertGreater(result["total_rating_delta"], 0)
        self.assertFalse(result["applied"])

    def test_eval_requires_human_approval_and_blocks_regressions(self):
        case = example("example-evaluate")
        for side in case.values():
            for row in side["cases"]:
                row["source"] = "human_offline_review"
        self.assertEqual(loop.evaluate(**case)["status"], "needs_human_approval")
        result = loop.evaluate(**case, approval={"id": "owner-review", "decision": "approved"})
        self.assertEqual(result["status"], "approved_for_manual_consideration")
        self.assertFalse(result["applied"])
        candidate = copy.deepcopy(case["candidate"])
        candidate["cases"][0]["ratings"]["clarity"] = 1
        self.assertEqual(loop.evaluate(case["baseline"], candidate)["status"], "revise")
        candidate["cases"][0]["guards"]["no_false_claims"] = False
        self.assertTrue(loop.evaluate(case["baseline"], candidate)["guard_failures"])

    def test_cli_commands_use_json_and_never_apply_a_decision(self):
        ledger = example("ledger")
        row = example("example-record")["feedback"]
        examples = {
            "recommend": {**example("example-recommend"), "ledger": ledger},
            "evaluate": example("example-evaluate"),
            "record": {"ledger": ledger, "feedback": row},
        }
        for cmd, payload in examples.items():
            with self.subTest(cmd=cmd):
                out = io.StringIO()
                self.assertEqual(loop.main([cmd], io.StringIO(json.dumps(payload)), out), 0)
                result = json.loads(out.getvalue())
                self.assertEqual(result["schema_version"], 1)
                self.assertFalse(result.get("applied", False))


if __name__ == "__main__":
    unittest.main()
