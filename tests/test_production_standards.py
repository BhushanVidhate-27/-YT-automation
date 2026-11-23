import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

import captioning
import documentary_enhancements as visuals
import production_standards as standards
import shot_density


class ProductionStandardsTests(unittest.TestCase):
    def test_global_director_style_block_is_required(self):
        good=[{"index":1,"single_action":"People build a river canal",
               "image_prompt":standards.STYLE_BLOCK+" People build a canal."}]
        self.assertTrue(standards.validate_storyboard(good,1))
        with self.assertRaisesRegex(ValueError,"style block"):
            standards.validate_storyboard([{"index":1,"single_action":"People build a canal",
                 "image_prompt":"random generic model prompt"}],1)

    def test_all_generated_image_prompts_get_shared_style(self):
        with tempfile.TemporaryDirectory() as temp:
            def ask(_):
                return {"scenes":[{"index":0,"subject":"Ancient engineers",
                   "single_action":"Workers lay out carefully cut stone blocks",
                   "prompt":"Cinematic wide view of building a Roman aqueduct.",
                   "shot_size":"wide","lighting":"warm morning light"}]}
            bible={"visual_description":"a fictional narrator in a dark blue cloak"}
            plan=visuals.plan_visuals("Roman aqueducts",
                ["Engineers assembled the blocks into an aqueduct."],bible,ask,temp)
            self.assertEqual(plan[0]["single_action"],
                             "Workers lay out carefully cut stone blocks")
            self.assertTrue(plan[0]["image_prompt"].startswith(standards.STYLE_BLOCK))

    def test_22s_scene_gets_minimum_ten_edits_per_minute(self):
        images,durations,edits=shot_density.expand_shots(
            ["reuse_this.jpg"],[22.0],[{"overlay_type":"chapter",
                                         "overlay_text":"ROMAN HISTORY"}])
        result=standards.validate_timeline(durations,edits)
        self.assertGreaterEqual(result["shots_per_minute"],10)
        self.assertEqual(len(set(images)),1)
        self.assertGreater(len(images),1)
        self.assertNotEqual(edits[0]["camera"],edits[1]["camera"])
        self.assertEqual(edits[0]["start_seconds"],0)
        self.assertAlmostEqual(edits[-1]["end_seconds"],22,places=3)

    def test_reject_slow_slideshow(self):
        with self.assertRaisesRegex(ValueError,"below minimum"):
            standards.validate_timeline([25.0,25.0],[{"camera":"pan_left"},
                                                        {"camera":"pan_right"}])

    def test_audio_first_caption_sidecars_in_both_languages(self):
        with tempfile.TemporaryDirectory() as temp:
            for name,sentences in [
                ("en",["An empire grew along the river.", "The city later expanded."]),
                ("hi",["नदी के किनारे एक साम्राज्य विकसित हुआ।",
                        "बाद में नगर का विस्तार हुआ।"])
            ]:
                filename=Path(temp)/f"captions_{name}.srt"
                captioning.save_srt(sentences,[5.0,6.5],filename)
                result=captioning.validate_srt(filename,11.5)
                self.assertGreaterEqual(result["caption_count"],2)

    def test_validate_provider_images_not_just_image_model(self):
        with tempfile.TemporaryDirectory() as temp:
            image_path=Path(temp)/"image.png"
            Image.new("RGB",(1024,720),"#335577").save(image_path)
            self.assertEqual(standards.validate_source_image(image_path)["width"],1024)
            Image.new("RGB",(80,80),"#335577").save(image_path)
            with self.assertRaises(ValueError):
                standards.validate_source_image(image_path)

    def test_mp4_integrity_gate_checks_fps_and_faststart(self):
        with tempfile.TemporaryDirectory() as temp:
            file=Path(temp)/"movie.mp4"
            file.write_bytes(b"ftyp"+b"moov"+b"mdat"+b"x"*60000)
            meta={"format":{"duration":"30.0"},"streams":[
                {"codec_type":"video","codec_name":"h264","width":1280,
                 "height":720,"avg_frame_rate":"24/1",
                 "pix_fmt":"yuv420p","profile":"High",
                 "color_space":"bt709","color_primaries":"bt709",
                 "color_transfer":"bt709"},
                {"codec_type":"audio","codec_name":"aac"}]}
            with patch.object(standards,"ffprobe",return_value=meta):
                result=standards.validate_video(file,30.0)
                self.assertTrue(result["faststart_verified"])
                self.assertEqual(result["fps"],24)
            meta["streams"][0]["avg_frame_rate"]="20/1"
            with patch.object(standards,"ffprobe",return_value=meta):
                with self.assertRaisesRegex(ValueError,"FPS"):
                    standards.validate_video(file,30.0)

    def test_1080p_i2v_reference_preparation(self):
        with tempfile.TemporaryDirectory() as temp:
            src=Path(temp)/"square.png"
            target=Path(temp)/"i2v.png"
            Image.new("RGB",(1024,1024),"#889977").save(src)
            standards.prepare_i2v_keyframe(src,target)
            with Image.open(target) as result:
                self.assertEqual(result.size,(1920,1080))


if __name__=="__main__":
    unittest.main()
