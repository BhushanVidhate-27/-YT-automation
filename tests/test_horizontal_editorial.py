import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from PIL import Image

import captioning
import editorial_profiles as ep
import production_standards as standards
import video_editor_agent as editor


class HorizontalVideoEditingTests(unittest.TestCase):
    def test_horizontal_safe_area_from_reference(self):
        self.assertEqual(ep.safe_bounds(1920,1080),(192,108,1728,918))
        rect=ep.lower_third_box(1920,1080)
        self.assertTrue(ep.validate_text_box(rect,1920,1080))
        self.assertEqual(ep.subtitle_margin(1080),162)

    def test_vertical_guide_is_future_profile_not_auto_cropped(self):
        self.assertEqual(ep.safe_bounds(1080,1920,"9:16"),(130,288,918,1344))
        with self.assertRaisesRegex(ValueError,"horizontal only"):
            ep.lower_third_box(1080,1920)

    def test_caption_wraps_to_two_lines_and_reports_speed(self):
        text="The ancient engineers studied the river and built another canal for the city."
        with tempfile.TemporaryDirectory() as temp:
            target=Path(temp)/"sample.srt"
            captioning.save_srt([text],[8.0],target)
            report=captioning.validate_srt(target,8.0)
            self.assertGreaterEqual(report["caption_count"],1)
            self.assertLessEqual(report["max_cpl"],42)
            self.assertFalse(any("Too many" in w["reason"] for w in report["cps_warnings"]))
            content=target.read_text()
            for block in content.strip().split("\n\n"):
                self.assertLessEqual(len(block.splitlines())-2,2)
                self.assertTrue(all(len(line)<=42 for line in block.splitlines()[2:]))

    def test_too_fast_caption_is_reported_without_faking_timing(self):
        cues=[(0.0,1.0,["This is an overly rapid subtitle line"])]
        report=ep.caption_metrics(cues)
        self.assertTrue(report["human_review_recommended"])

    def test_hard_cuts_are_default_and_chapter_fades_explicit(self):
        self.assertEqual(ep.transition_policy([{"shot_type":"illustration"}])
                         ["hard_cut_fraction"],1)
        with self.assertRaisesRegex(ValueError,"chapter"):
            ep.transition_policy([{"transition":"fade","shot_type":"illustration"},
                                  *[{"transition":"cut"} for _ in range(10)]])

    def test_editor_invalid_fades_convert_to_cuts(self):
        shots=editor.normalize_edit({"edits":[{
            "index":0,"shot_type":"illustration","transition":"fade"}]},1)
        self.assertEqual(shots[0]["transition"],"cut")

    def test_export_flags_are_explicit_and_comparable(self):
        args=ep.export_video_args(24,"delivery")
        self.assertIn("20",args)
        self.assertIn("high",args)
        self.assertIn("bt709",args)
        self.assertIn("yuv420p",args)
        self.assertEqual(args[args.index("-g")+1],"12")

    def test_even_odd_orientation_rejected(self):
        with unittest.mock.patch.dict("os.environ",{"VIDEO_WIDTH":"1080",
                          "VIDEO_HEIGHT":"1920"}):
            with self.assertRaisesRegex(ValueError,"16:9 only"):
                standards.policy()

    @unittest.skipUnless(shutil.which("ffmpeg"),"FFmpeg unavailable")
    def test_actual_cosine_ken_burns_renders_short_synthetic_clip(self):
        with tempfile.TemporaryDirectory() as td:
            image=Path(td)/"picture.png"
            Image.new("RGB",(640,360),"#445577").save(image)
            vf=editor.camera_filter("push_in",24,fps=24,size=(320,180))
            for camera in ("push_in","pull_out","pan_left","pan_right","hold"):
                vf=editor.camera_filter(camera,24,fps=24,size=(320,180))
                cmd=["ffmpeg","-hide_banner","-loglevel","error","-y",
                     "-loop","1","-framerate","24","-i",str(image),
                     "-vf",vf+",format=yuv420p","-frames:v","24",
                     "-f","null","-"]
                subprocess.run(cmd,check=True,timeout=30)


if __name__=="__main__":
    unittest.main()
