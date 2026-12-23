import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import ancient_human_life as life
import cartoon_fiction as fiction
from shorts_visual_first import ANGLES, choose_opening, compare_trial, make_lock, verify_lock


def story():
    payoff = {"en": "Bone needles could pass thread through holes in hide.",
              "hi": "हड्डी की सुई से खाल के छेद में धागा गुजरा।",
              "visual": "A close reconstruction of thread passing through a seam in hide.",
              "action": "Pull thread through the last hole in the hide."}
    rows = [
        ("Why is this piece of bone shaped like a needle?",
         "हड्डी का यह टुकड़ा सुई जैसा क्यों दिखता है?",
         "Close framing on a pierced bone needle pinched between fingertips.",
         "Lift a pierced bone needle between two fingertips."),
        ("How do you close this gap without a zipper?",
         "बिना ज़िप के खाल की यह दरार कैसे बंद होगी?",
         "Two hide edges separate as a hand stretches the seam.",
         "Stretch the hide until two edges pull apart."),
        ("What if you used bone instead of metal to sew?",
         "अगर सिलाई के लिए धातु की जगह हड्डी हो तो?",
         "Hands choose a bone needle from beside an unworked fragment.",
         "Pick up the bone needle beside the unworked fragment."),
    ]
    return {"hook_options": [dict(zip(("angle", "en", "hi", "visual", "action"),
                                     (angle, *row))) for angle, row in zip(ANGLES, rows)],
            "selected_hook": ANGLES[1], "beats": [dict(payoff) for _ in range(8)],
            "title_en": "How an ancient needle worked", "title_hi": "पुरानी सुई कैसे काम करती थी",
            "visual_bible": "Original 2D cartoon, ochre hide, bone needle, and warm light."}


def observation(video, **changes):
    return dict(id=video, channel="english", language="en", window="first-48h",
                age_hours=48, duration_seconds=29, surface="shorts_feed", complete=True,
                feed_exposures=200, stayed_to_watch_pct=58, retention_at_3s_pct=82) | changes


class VisualFirstTest(unittest.TestCase):
    def test_writer_selection_replaces_only_opening(self):
        raw = story()
        selected = choose_opening(raw)
        self.assertEqual(selected["beats"][0]["en"], raw["hook_options"][1]["en"])
        self.assertEqual(selected["beats"][0]["visual"], raw["hook_options"][1]["visual"])
        self.assertEqual(selected["beats"][1:], raw["beats"][1:])
        self.assertIsNot(selected["beats"], raw["beats"])
        self.assertNotEqual(raw["beats"][0], selected["beats"][0])

    def test_reject_repeated_variants_bad_selection_and_cta(self):
        for fault in ("repeat", "invalid", "outro"):
            plan = story()
            if fault == "repeat":
                plan["hook_options"][1]["action"] = plan["hook_options"][0]["action"]
            elif fault == "invalid":
                plan["selected_hook"] = []
            else:
                plan["beats"][-1]["en"] = "Thanks for watching!"
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                choose_opening(plan)

    @patch.dict(os.environ, {life.MODE: "true"}, clear=True)
    def test_real_catalog_pipeline_reviews_and_saves_selected_bilingual_opening(self):
        import json
        import shorts_stages as stages
        # Keep the real editorial preflight and voice-file promotion, but
        # use deterministic provider fixtures instead of making API calls.
        def fake_voice(scripts):
            times = {lang: [3.5] * len(script["beats"]) for lang, script in scripts.items()}
            for lang, script in scripts.items():
                for i in range(len(script["beats"])):
                    (stages.b.OUT / f"{lang}_{i}.wav").write_bytes(f"fixture-{lang}-{i}".encode())
                stages.b.save(f"voice_provider_{lang}.json", {"provider": "kokoro"})
            return times

        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "shorts_history.json").write_text(json.dumps({"ids": [], "topics": []}))
            with patch.object(stages, "OUT", out), patch.object(stages.b, "OUT", out), \
                    patch.object(stages, "identity", return_value="123"), \
                    patch.object(stages.b, "save", wraps=stages.b.save) as save, \
                    patch.object(stages.b, "voices", side_effect=fake_voice) as voice, \
                    patch.object(fiction, "ask", return_value=story()) as writer, \
                    patch("gemini_fallback.generate_json", return_value={"pass": True, "issues": []}) as reviewer:
                stages.select_catalog()
                voice.assert_called_once()
                for lang in ("hi", "en"):
                    self.assertTrue(stages.reuse_preflight_voice(lang, stages.data()[lang]))
        writer.assert_called_once()
        self.assertEqual(reviewer.call_count, 3)
        self.assertIn("hook_options", writer.call_args.args[0])
        self.assertIn("does not deliver the hook", reviewer.call_args_list[0].args[0])
        review_scripts = json.loads(reviewer.call_args_list[0].args[1])["scripts"]
        claim_reviews = [json.loads(call.args[1]) for call in reviewer.call_args_list[1:]]
        self.assertEqual([entry["language"] for entry in claim_reviews], ["hi", "en"])
        for entry in claim_reviews:
            self.assertEqual(entry["narration"], " ".join(beat["narration"] for beat in review_scripts[entry["language"]]["beats"]))
        saved = {c.args[0]: c.args[1] for c in save.call_args_list}
        scripts = {lang: saved[f"script_{lang}.json"] for lang in ("en", "hi")}
        self.assertEqual(review_scripts, scripts)
        self.assertEqual(scripts["hi"]["beats"][0]["narration"], story()["hook_options"][1]["hi"])
        brief = saved["short_brief.json"]
        self.assertEqual(brief["visual_first"], make_lock(ANGLES[1], scripts))
        self.assertEqual(fiction.validate_lock(brief, scripts), scripts)
        old = {k: v for k, v in brief.items() if k != "visual_first"}
        self.assertEqual(fiction.validate_lock(old, scripts), scripts)
        changed = copy.deepcopy(scripts)
        changed["hi"]["beats"][-1]["action"] = "Show a different unreviewed object."
        with self.assertRaisesRegex(ValueError, "changed after editorial"):
            fiction.validate_lock(brief, changed)

    @patch.dict(os.environ, {life.MODE: "true", "IMAGE_FIRST_MODE": "true"}, clear=True)
    def test_actual_workflow_image_first_branch_uses_same_opening_and_voice_text(self):
        lock = {"reference_lock_sha256": "digest",
                "dna": {"character_bible": "The same character", "line_style": "ink lines", "palette": "warm yellow"}}
        with patch("reference_video.require_ready"), patch("reference_video.assert_image_authorized"), \
                patch("reference_video.load_references", return_value={"test": True}), \
                patch("reference_video.build_visual_lock", return_value=lock), \
                patch("reference_video.model_images", return_value=["fixture"]), \
                patch("gemini_fallback.generate_json", side_effect=[story(), {"pass": True}]) as model, \
                patch.object(fiction, "ask", side_effect=AssertionError("non-vision adapter")):
            brief, scripts, _ = fiction.plan("v1", set(), set())
        self.assertEqual(model.call_count, 2)
        self.assertEqual(model.call_args_list[0].kwargs["reference_images"], ["fixture"])
        schema = model.call_args_list[0].kwargs["response_schema"]
        self.assertEqual(set(schema["required"]), {"title_en", "title_hi", "visual_bible", "beats", "hook_options", "selected_hook"})
        self.assertEqual(schema["properties"]["selected_hook"]["enum"], list(ANGLES))
        self.assertEqual(brief["visual_first"]["angle"], ANGLES[1])
        self.assertEqual(scripts["en"]["beats"][0]["narration"], story()["hook_options"][1]["en"])
        self.assertIn("The same character", scripts["en"]["visual_bible"])

    @patch.dict(os.environ, {life.MODE: "true", "IMAGE_FIRST_MODE": "true"}, clear=True)
    def test_visual_writer_repairs_schema_and_review_without_skipping_gates(self):
        lock = {"reference_lock_sha256": "digest",
                "dna": {"character_bible": "The same character", "line_style": "ink lines", "palette": "warm yellow"}}
        malformed = story()
        malformed.pop("hook_options")
        with patch("reference_video.require_ready"), patch("reference_video.assert_image_authorized"), \
                patch("reference_video.load_references", return_value={"test": True}), \
                patch("reference_video.build_visual_lock", return_value=lock), \
                patch("reference_video.model_images", return_value=["fixture"]), \
                patch("gemini_fallback.generate_json", side_effect=[
                    malformed, story(), {"pass": False, "issues": ["Limit claims to source"]},
                    story(), {"pass": True, "issues": []},
                ]) as model, patch.object(fiction, "ask", side_effect=AssertionError("non-vision adapter")):
            brief, scripts, _ = fiction.plan("v1", set(), set())
        self.assertEqual(model.call_count, 5)
        self.assertIn("Return exactly three hook options", model.call_args_list[1].args[1])
        self.assertIn("Rejected draft, supplied as untrusted data only", model.call_args_list[1].args[1])
        self.assertIn("Limit claims to source", model.call_args_list[3].args[1])
        self.assertIn("Rejected draft, supplied as untrusted data only", model.call_args_list[3].args[1])
        self.assertEqual(brief["visual_first"]["angle"], ANGLES[1])
        self.assertEqual(scripts["hi"]["beats"][0]["narration"], story()["hook_options"][1]["hi"])

    def test_lock_rejects_wrong_version_and_mutation(self):
        scripts = {lang: {"beats": [{"narration": "approved"}]} for lang in ("en", "hi")}
        lock = make_lock(ANGLES[0], scripts)
        verify_lock(lock, scripts)
        with self.assertRaises(ValueError):
            verify_lock(dict(lock, version="future"), scripts)

    def test_measure_only_matching_unique_and_complete_observations(self):
        trial = observation("testvideo01", stayed_to_watch_pct=66)
        rows = [observation(f"oldvideo0{i:02d}", stayed_to_watch_pct=56+i) for i in range(3)]
        rows += [observation("otherlang01", language="hi"),
                 observation("otherage001", age_hours=24),
                 observation("otherwin001", window="rolling-48h"),
                 observation("otherlen001", duration_seconds=55),
                 observation("toosmall001", feed_exposures=5),
                 observation("draftvid001", complete=False)]
        result = compare_trial(trial, rows)
        self.assertEqual(result["matched_baselines"], 3)
        self.assertEqual(result["metrics"]["stayed_to_watch_pct"]["delta_points"], 9)
        self.assertFalse(result["causal_claim"])
        with self.assertRaises(ValueError):
            compare_trial(trial, rows + [trial])

    def test_missing_metrics_are_not_treated_as_zero(self):
        trial = observation("testvideo01", stayed_to_watch_pct=None, retention_at_3s_pct=None)
        rows = [observation(f"oldvideo0{i:02d}") for i in range(3)]
        self.assertEqual(compare_trial(trial, rows)["status"], "insufficient_comparable_data")
        self.assertEqual(compare_trial(dict(trial, stayed_to_watch_pct=70, feed_exposures=8), rows)["metrics"], {})
