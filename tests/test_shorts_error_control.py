import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cartoon_fiction
import manual_pipeline
import production_policy
import shorts_stages as stages
from shorts_timing import NarrationTimingError, plan


class ShortsErrorControl(unittest.TestCase):
    def test_timing_failure_names_offending_beat(self):
        with self.assertRaisesRegex(NarrationTimingError, r"Beat 8: 6.5[78]s"):
            plan([3.775,5.425,4.825,3.85,5.075,4.425,5,6.575])
        self.assertEqual(len(plan([3.5] * 8)),8)

    def test_model_must_approve_cleanly(self):
        with patch.object(manual_pipeline, "model", return_value={"pass":True,"issues":["too broad"]}):
            with self.assertRaises(manual_pipeline.EditorialClaimRejected):
                manual_pipeline.check_editorial_claims("en","bread","bread everywhere","one site")

    def test_revises_candidate_and_stops_after_three_rejections(self):
        source={"id":"fixture","topic":"bread","text":"one site"}
        script={lang:{"beats":[]} for lang in ("hi","en")}
        with patch.object(cartoon_fiction, "available_premises", return_value=[source]), \
             patch.object(cartoon_fiction, "validate_plan", return_value=("bread",script)), \
             patch.object(cartoon_fiction, "ask", return_value={}) as generator, \
             patch.dict(os.environ, {"IMAGE_FIRST_MODE":"false"}):
            def check(*args):
                raise NarrationTimingError("en: Beat 8 too long")
            with self.assertRaises(cartoon_fiction.EditorialRecoveryExhausted):
                cartoon_fiction.plan("v1",set(),set(),preflight=check)
            self.assertEqual(generator.call_count,3)
            self.assertIn("Beat 8",generator.call_args.args[0])
            generator.reset_mock()
            with self.assertRaises(production_policy.RetryLater):
                cartoon_fiction.plan("v1",set(),set(),preflight=lambda *_: self.defer())
            self.assertEqual(generator.call_count,1)

    @staticmethod
    def defer():
        raise production_policy.RetryLater("quota")

    def test_preflight_never_synthesizes_after_claim_rejection(self):
        script={lang:{"title":"title","beats":[{"narration":"line"}]} for lang in ("hi","en")}
        with patch.object(stages.b,"voices") as voices, patch.object(
            manual_pipeline,"check_editorial_claims",
            side_effect=manual_pipeline.EditorialClaimRejected("scope"),
        ):
            with self.assertRaises(manual_pipeline.EditorialClaimRejected):
                stages.preflight_candidate({},script,{"text":"one site"})
            voices.assert_not_called()

    def test_preflight_audio_reused_only_if_script_and_bytes_match(self):
        scripts={lang:{"title":"title","beats":[{"narration":"line"}]} for lang in ("hi","en")}
        def fake_voice(_scripts):
            for lang in ("hi","en"):
                (stages.b.OUT/f"{lang}_0.wav").write_bytes(b"test audio")
                stages.b.save(f"voice_provider_{lang}.json",{"provider":"kokoro"})
            stages.b.save("audio_timeline.json",{"hi":[3],"en":[3]})
            return {"hi":[3],"en":[3]}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            with patch.object(stages,"OUT",out),patch.object(stages.b,"OUT",out), \
                 patch.object(stages,"identity",return_value="123"), \
                 patch.object(stages,"data",return_value=scripts), \
                 patch.object(stages.b,"voices",side_effect=fake_voice), \
                 patch.object(manual_pipeline,"check_editorial_claims"):
                stages.preflight_candidate({},scripts,{"text":"one site"})
                self.assertTrue(stages.reuse_preflight_voice("en",scripts["en"]))
                self.assertFalse(stages.reuse_preflight_voice("en",{"title":"changed"}))
                (out/"en_0.wav").write_bytes(b"tampered")
                self.assertFalse(stages.reuse_preflight_voice("en",scripts["en"]))

    def test_typed_errors_have_distinct_holds(self):
        self.assertEqual(production_policy.failure_state(NarrationTimingError("long")), "review_required")
        self.assertEqual(production_policy.failure_state(production_policy.RetryLater("quota")), "deferred")
        self.assertEqual(production_policy.failure_state(ValueError("unexpected")), "failed")
