"""Reference-aware one-click entertainment settings and private-upload isolation."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

import entertainment_autopilot as autopilot
import entertainment_script
import youtube_uploader


class AutoDirectionTests(unittest.TestCase):
    def test_youtube_iso_duration_parsing(self):
        self.assertEqual(autopilot.parse_youtube_duration("PT9M12S"),552)
        self.assertEqual(autopilot.parse_youtube_duration("PT1H2M3S"),3723)
        self.assertEqual(autopilot.parse_youtube_duration("P1DT3H"),97200)
        for val in ("nonsense","PT0S","PT",""):
            with self.subTest(val=val),self.assertRaises(ValueError):
                autopilot.parse_youtube_duration(val)

    def test_reference_duration_controls_story_budget(self):
        short=autopilot.plan({"video_id":"aaa","duration_seconds":540},
                             {"genre":"mystery","topic":"A secret chamber"})
        long=autopilot.plan({"video_id":"bbb","duration_seconds":625},
                            {"genre":"survival thriller","topic":"The final escape"})
        self.assertEqual(short["target_duration_seconds"],540)
        self.assertEqual(long["target_duration_seconds"],625)
        self.assertLess(short["target_words_per_act"],long["target_words_per_act"])
        self.assertLess(short["target_scenes"],long["target_scenes"])
        self.assertEqual(long["entertainment_visual_style"],"survival-noir")
        self.assertEqual(long["youtube_visibility"],"private")
        self.assertTrue(long["burn_subtitles"])
        self.assertFalse(long["kaggle_motion"])
        self.assertEqual(long["video_renderer"],"ffmpeg")

    def test_reference_limits_are_automatic_and_safe(self):
        too_short=autopilot.plan({"duration_seconds":100},{"topic":"A strange event"})
        too_long=autopilot.plan({"duration_seconds":7200},{"topic":"A strange event"})
        missing=autopilot.plan({},{"topic":"An internet mystery"})
        self.assertEqual(too_short["target_duration_seconds"],510)
        self.assertEqual(too_long["target_duration_seconds"],630)
        self.assertEqual(missing["target_duration_seconds"],600)
        self.assertEqual(missing["source"],"fallback_no_reference_length")
        self.assertEqual(missing["entertainment_visual_style"],"meme-adventure")

    def test_github_env_and_saved_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            metadata=folder/"discovery.json"
            metadata.write_text(json.dumps({
                "source":{"video_id":"abcdef","duration_seconds":570},
                "research":{"topic":"The haunted bridge","genre":"survival"}
            }))
            result=autopilot.build_from_discovery(metadata,folder)
            settings=autopilot.github_env(result)
            self.assertIn("TARGET_SCENES=",settings)
            self.assertIn("TARGET_WORDS_PER_ACT=",settings)
            self.assertIn("BURN_SUBTITLES=true",settings)
            self.assertTrue((folder/"entertainment_autopilot.json").exists())

    def test_script_respects_autopilot_word_target(self):
        with patch.dict(os.environ,{"TARGET_WORDS_PER_ACT":"310"}):
            prompt=entertainment_script.prompt("Mystery",2,["I found a gate"])
        self.assertIn("aiming at 310 spoken words",prompt)
        with patch.dict(os.environ,{"TARGET_WORDS_PER_ACT":"10000"}):
            self.assertEqual(entertainment_script.section_word_target(),315)


class PrivateUploadIsolationTests(unittest.TestCase):
    @patch("youtube_uploader.process")
    @patch("youtube_uploader.pending_manifests")
    @patch("youtube_uploader.drive_client")
    def test_auto_upload_ignores_old_ready_episodes(self,drive,pending,process):
        drive.return_value=Mock()
        process.return_value={"result":"private_test"}
        pending.return_value=[
            ({"id":"old"},{"id":"o"},{"production_id":"gha_11_1"}),
            ({"id":"new"},{"id":"n"},{"production_id":"gha_12_1"})
        ]
        with patch.dict(os.environ,{
            "ONLY_PRODUCTION_ID":"gha_12_1",
            "GOOGLE_DRIVE_FOLDER_ID":"folder",
            "ENABLE_PRIVATE_UPLOAD":"false"
        }):
            youtube_uploader.main()
        self.assertEqual(process.call_count,1)
        self.assertEqual(process.call_args.args[4]["production_id"],"gha_12_1")

    @patch("youtube_uploader.pending_manifests",return_value=[])
    @patch("youtube_uploader.drive_client")
    def test_missing_production_reports_error(self,drive,pending):
        with patch.dict(os.environ,{
            "ONLY_PRODUCTION_ID":"gha_12_1",
            "GOOGLE_DRIVE_FOLDER_ID":"folder",
            "ENABLE_PRIVATE_UPLOAD":"false"
        }):
            with self.assertRaisesRegex(RuntimeError,"missing Drive READY"):
                youtube_uploader.main()


if __name__=="__main__":
    unittest.main()
