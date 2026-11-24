import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import entertainment_script as writer
import documentary_v2 as doc


def draft(words):
    start="I reached the gate. My hands shook. I lifted the key. I watched the door."
    return start+" "+" ".join(["stone"]*(words-len(start.split())))+"."


class BudgetRecoveryTests(unittest.TestCase):
    def test_actual_failed_272_word_act_is_accepted(self):
        with patch.dict(os.environ,{"TARGET_WORDS_PER_ACT":"315"}):
            calls=[]
            def ask(prompt):
                calls.append(prompt)
                return {"narration":draft(272)}
            result,qa=writer.build_section("Original story",2,[draft(317)],ask)
            self.assertEqual(len(result.split()),272)
            self.assertEqual(len(calls),1)
            self.assertEqual(qa["actual_words"],272)
            self.assertEqual(writer.act_word_target([draft(317),result]),325)

    def test_clean_draft_retained_if_later_attempts_fail(self):
        results=iter([{"narration":draft(240)},{"narration":"Tiny."},{},None])
        with patch.dict(os.environ,{"TARGET_WORDS_PER_ACT":"315"}):
            result,qa=writer.build_section("Story",2,[draft(317)],lambda p:next(results))
        self.assertEqual(len(result.split()),240)
        self.assertTrue(qa["fallback_used"])
        self.assertEqual(len(qa["attempt_history"]),4)

    def test_bad_opening_not_accepted_as_fallback(self):
        with self.assertRaisesRegex(ValueError,"generic opening"):
            writer.build_section("Story",1,[],lambda p:{"narration":"Welcome. "+draft(260)})

    def test_api_usage_is_logged_without_raw_response(self):
        class Response:
            def json(self):
                return {"choices":[{"finish_reason":"stop","message":{"content":'{"narration":"private draft"}'}}],
                    "usage":{"prompt_tokens":2000,"completion_tokens":420,"total_tokens":2420}}
        with tempfile.TemporaryDirectory() as tmp, patch.object(doc,"OUT",Path(tmp)), \
             patch.object(doc,"post",return_value=Response()), \
             patch.dict(os.environ,{"MODEL_BASE_URL":"https://example.invalid","MODEL_API_KEY":"secret","MODEL_NAME":"model"}):
            self.assertEqual(doc.llm("test")["narration"],"private draft")
            raw=(Path(tmp)/"llm_usage.jsonl").read_text()
            self.assertNotIn("private draft",raw)
            self.assertNotIn("secret",raw)
            self.assertEqual(json.loads(raw)["completion_tokens"],420)

    def test_truncated_model_response_is_distinct(self):
        class Response:
            def json(self):
                return {"choices":[{"finish_reason":"length","message":{"content":"{}"}}]}
        with tempfile.TemporaryDirectory() as tmp, patch.object(doc,"OUT",Path(tmp)), \
             patch.object(doc,"post",return_value=Response()), \
             patch.dict(os.environ,{"MODEL_BASE_URL":"https://example.invalid","MODEL_API_KEY":"secret","MODEL_NAME":"model"}):
            with self.assertRaisesRegex(ValueError,"finish_reason=length"):
                doc.llm("test")
