import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from reference_analysis import chapter_summary,licensed_media_path,analyze
from entertainment_autopilot import plan


class ReferenceAnalysisTests(unittest.TestCase):
    def test_chapter_metadata_not_scene_analysis(self):
        result=chapter_summary("0:00 intro\n1:00 first event\n3:00 ending",300)
        self.assertEqual(result["chapter_count"],3)
        self.assertEqual(result["mean_chapter_seconds"],100)
        self.assertFalse(analyze({"duration_seconds":300,"description":"no markers"})["visual_analysis_available"])

    def test_owned_clip_requires_explicit_license_and_matching_id(self):
        with tempfile.TemporaryDirectory() as folder:
            clip=Path(folder)/"abcdefghijk.mp4"
            clip.touch()
            with patch.dict(os.environ,{"REFERENCE_MEDIA_ROOT":folder,"REFERENCE_MEDIA_LICENSE_CONFIRMED":"false"}):
                self.assertIsNone(licensed_media_path("abcdefghijk"))
            with patch.dict(os.environ,{"REFERENCE_MEDIA_ROOT":folder,"REFERENCE_MEDIA_LICENSE_CONFIRMED":"true"}):
                self.assertEqual(licensed_media_path("abcdefghijk"),clip.resolve())
                self.assertIsNone(licensed_media_path("../evil.mp4"))

    def test_cut_rate_influences_budget_only_with_visual_measurement(self):
        source={"duration_seconds":600,"pacing_analysis":{"visual_analysis_available":True,
                "estimated_cuts_per_minute":100}}
        self.assertEqual(plan(source,{})["target_shots_per_minute"],16)
        source["pacing_analysis"]["visual_analysis_available"]=False
        self.assertEqual(plan(source,{})["target_shots_per_minute"],12)
