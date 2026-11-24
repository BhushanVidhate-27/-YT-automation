"""Offline unattended-production recovery tests: no API secrets, no paid calls."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import documentary_v2 as documentary
import script_narration as spoken


def valid_260_words():
    sentences=[
        "Engineers mapped the water route across a wide plain before construction began.",
        "The channel passed through hills and valleys, so workers measured each change carefully.",
        "Local builders placed stone blocks and reinforced the places where rain weakened the earth.",
        "Their work connected the surrounding settlements with a dependable water supply.",
        "A small change in slope could cause the flow to stop or damage the banks.",
    ]
    return " ".join(sentences * 4)


class OvernightScriptRecoveryTests(unittest.TestCase):
    def test_short_draft_is_regenerated_automatically(self):
        calls=[]
        long_text=valid_260_words()
        def ask(prompt):
            calls.append(prompt)
            if "Revise section" in prompt:
                return {"narration":long_text}
            return {"narration":"A tiny draft." if len([
                x for x in calls if "Revise section" not in x
            ])==1 else long_text}
        text,report=spoken.build_section("Roman aqueducts",2,"previous ending",ask)
        self.assertEqual(text,long_text)
        self.assertEqual(report["draft_attempts"],2)
        self.assertFalse(report["editor_fallback_used"])
        self.assertTrue(any("STRICT LENGTH REPAIR" in x for x in calls))

    def test_malformed_json_and_empty_responses_recover(self):
        calls=[]
        def ask(prompt):
            calls.append(prompt)
            if len(calls)==1:
                raise ValueError("Invalid JSON from model")
            if len(calls)==2:
                return {}
            return {"narration":valid_260_words()}
        text,report=spoken.build_section("Ancient canals",3,"prior",ask)
        self.assertGreaterEqual(len(text.split()),190)
        self.assertEqual(report["draft_attempts"],3)

    def test_transient_api_failure_retries_the_draft(self):
        calls=[]
        def ask(prompt):
            calls.append(prompt)
            if len(calls)==1:
                raise RuntimeError("API failed after retries: HTTP 429")
            return {"narration":valid_260_words()}
        text,report=spoken.build_section("Ancient canals",3,"prior",ask)
        self.assertGreaterEqual(len(text.split()),190)
        self.assertEqual(report["draft_attempts"],2)

    def test_failed_editor_falls_back_to_clean_draft_without_changing_numbers(self):
        draft=("The aqueduct had 40 supports built along a hilltop route. " * 23).strip()
        calls=[]
        def ask(prompt):
            calls.append(prompt)
            if "Revise section" in prompt:
                return {"narration":draft.replace("40","50")}
            return {"narration":draft}
        text,report=spoken.build_section("Aqueducts",2,"previous",ask)
        self.assertEqual(text,draft)
        self.assertTrue(report["editor_fallback_used"])
        self.assertEqual(report["editor_attempts"],2)
        self.assertEqual(sum("Revise section" in x for x in calls),2)

    def test_unrecoverable_short_draft_fails_after_bounded_attempts(self):
        calls=[]
        def ask(prompt):
            calls.append(prompt)
            return {"narration":"Too short."}
        with self.assertRaisesRegex(RuntimeError,"after 4 drafts"):
            spoken.build_section("Ancient history",4,"prior",ask)
        self.assertEqual(len(calls),4)

    def test_bad_opening_requires_regeneration_when_editor_cannot_fix(self):
        draft="Welcome back. "+valid_260_words()
        count={"draft":0,"edit":0}
        def ask(prompt):
            if "Revise section" in prompt:
                count["edit"]+=1
                return {"narration":draft if count["draft"]==1 else valid_260_words()}
            count["draft"]+=1
            return {"narration":draft if count["draft"]==1 else valid_260_words()}
        text,report=spoken.build_section("Ancient history",1,"",ask)
        self.assertFalse(spoken.audit(text,opening=True)["generic_opening"])
        self.assertEqual(report["draft_attempts"],2)
        self.assertEqual(count["edit"],3)

    def test_end_to_end_five_section_script_and_validated_cache(self):
        calls=[]
        def ask(prompt):
            calls.append(prompt)
            return {"narration":valid_260_words()}
        with tempfile.TemporaryDirectory() as td:
            output=Path(td)
            with patch.object(documentary,"OUT",output), \
                 patch.object(documentary,"llm",side_effect=ask):
                first=documentary.script("Historical canals")
                self.assertEqual(first["editorial_status"],"UNREVIEWED")
                self.assertGreaterEqual(first["word_count"],900)
                audit=json.loads((output/"script_audit.json").read_text())
                self.assertEqual(len(audit["section_checks"]),5)
                self.assertFalse(audit["historical_claims_verified"])
                self.assertEqual(len(calls),10)  # draft + edit for each
                # Repeat does not spend API calls on identical validated sections.
                documentary.script("Historical canals")
                self.assertEqual(len(calls),10)
                # Corrupt one cache file; rebuild just that section and downstream
                # prompt-dependent sections, without trusting stale narration.
                cache=output/"section_03.json"
                row=json.loads(cache.read_text())
                row["narration"]="Too short."
                cache.write_text(json.dumps(row))
                documentary.script("Historical canals")
                self.assertEqual(len(calls),12)
                # Different topics cannot share a section cache.
                documentary.script("History of trade")
                self.assertEqual(len(calls),22)


if __name__=="__main__":
    unittest.main()
