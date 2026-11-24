import tempfile
import unittest
from pathlib import Path
from performance_media import phrase_plan, measured_captions, cue_events
from captioning import validate_srt
from speech_actor import draw_actor,prop_for_shot


class PerformanceTests(unittest.TestCase):
    def test_measured_captions_use_actual_phrase_lengths(self):
        groups=[["First spoken phrase","Second spoken phrase"],["Final phrase"]]
        with tempfile.TemporaryDirectory() as root:
            path, lengths=measured_captions(groups,[1.0,2.25,1.5],Path(root)/"captions.srt")
            self.assertEqual(lengths,[3.25,1.5])
            self.assertIn("00:00:01,000 --> 00:00:03,250",path.read_text())
            self.assertEqual(validate_srt(path,4.75)["caption_count"],3)

    def test_phrase_plan_keeps_every_word(self):
        scene="A short sentence with another strange discovery in the middle of the night."
        self.assertEqual(" ".join(" ".join(phrase_plan([scene])[0]).split()),scene)

    def test_cues_are_not_repeated_on_cuts(self):
        shots=[{"source_scene":1,"start_seconds":0,"sfx_cue":"impact"},
               {"source_scene":1,"start_seconds":5,"sfx_cue":"impact"},
               {"source_scene":2,"start_seconds":10,"sfx_cue":"none"}]
        self.assertEqual(cue_events(shots),[(.18,"impact")])

    def test_rig_draws_supported_prop(self):
        self.assertEqual(prop_for_shot({"prop":"a torch"}),"torch")
        self.assertIsNone(prop_for_shot({"prop":"a car"}))
        self.assertNotEqual(draw_actor(4,prop="torch").tobytes(),draw_actor(4).tobytes())

    def test_entertainment_malformed_response_recovers(self):
        import entertainment_script as script
        # An invalid response should consume an attempt and not escape immediately.
        calls=[]
        def ask(prompt):
            calls.append(prompt)
            raise ValueError("invalid JSON")
        with self.assertRaisesRegex(ValueError,"after 4 attempts"):
            script.build_section("Original story",1,[],ask)
        self.assertEqual(len(calls),4)
