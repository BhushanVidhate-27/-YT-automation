"""Offline checks for the opt-in entertainment animation pilot."""
import tempfile
import unittest
from pathlib import Path

from stickman_actor import draw_character, generate_frames, RIG_FRAMES
from entertainment_discovery import original_episode_brief, manual_discovery
from entertainment_quality_gate import assess, verify


class StickmanEntertainmentTests(unittest.TestCase):
    def test_blink_mouth_and_gestures_are_real_different_frames(self):
        frames=[draw_character(i) for i in (0,2,7,15)]
        self.assertEqual(len({frame.tobytes() for frame in frames}),4)
        self.assertEqual(frames[0].mode,"RGBA")
        self.assertEqual(frames[0].getpixel((0,0))[3],0)

    def test_animation_sequence_written(self):
        with tempfile.TemporaryDirectory() as td:
            folder=generate_frames(td)
            self.assertEqual(len(list(Path(folder).glob("stick_*.png"))),RIG_FRAMES)

    def test_no_slideshow_gate_rejects_blinking_host_over_still(self):
        report={"english_audio_seconds":600,"hindi_audio_seconds":600}
        result=assess(report,{"character_rig_animated":True})
        self.assertFalse(result["passed"])
        self.assertIn("animated_environment",result["missing"])

    def test_duration_is_enforced(self):
        report={"english_audio_seconds":180,"hindi_audio_seconds":600}
        result=assess(report,{})
        self.assertFalse(result["duration_ok"])

    def test_trial_reports_failure_without_claiming_quality_approval(self):
        import json
        with tempfile.TemporaryDirectory() as td:
            path=Path(td)
            (path/"render_report.json").write_text(json.dumps({
                "english_audio_seconds":600,"hindi_audio_seconds":600}))
            result=verify(path,strict=False)
            self.assertFalse(result["passed"])
            self.assertTrue(result["trial_accepted"])
            self.assertFalse(result["quality_approved"])

    def test_manual_trial_topic_skips_search_and_is_honestly_labeled(self):
        import json
        with tempfile.TemporaryDirectory() as td:
            topic="A stickman is trapped inside a medieval clock tower"
            self.assertEqual(manual_discovery(topic,td),topic)
            payload=json.loads((Path(td)/"discovery.json").read_text())
            self.assertEqual(payload["source"]["type"],"user_supplied_topic")
            self.assertNotIn("video_id",payload["source"])
            self.assertEqual(payload["research"]["topic"],topic)
            with self.assertRaises(ValueError):
                manual_discovery("short",td)

    def test_reference_transcript_not_reused_as_story(self):
        seen=[]
        def ask(prompt):
            seen.append(prompt)
            return {"topic":"Stickman accidentally lands in a medieval castle",
                    "original_angle":"original comedy","genre":"historical"}
        source={"title":"Some viral video","channel":"Other channel",
                "views":1_500_000,"transcript":"PRIVATE ORIGINAL TRANSCRIPT"}
        result=original_episode_brief(source,ask)
        self.assertEqual(result["genre"],"historical")
        self.assertIn("direct-to-camera",seen[0])
        self.assertIn("ten minutes",seen[0])
        self.assertNotIn("PRIVATE ORIGINAL TRANSCRIPT",seen[0])


if __name__=="__main__":
    unittest.main()
