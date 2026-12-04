import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image,ImageDraw
from visual_framing import frame_scene,make_scene_review

class VisualFramingTests(unittest.TestCase):
    def test_native_fills_frame(self):
        image=Image.new("RGB",(640,360),"#669966")
        framed,mode=frame_scene(image,(1280,720))
        self.assertEqual((framed.size,mode),((1280,720),"near-native"))
        self.assertEqual(framed.getpixel((0,0)),(102,153,102))

    def test_wide_edge_objects_stay_visible_during_left_and_right_sweeps(self):
        image=Image.new("RGB",(900,300),"#eeeeee")
        draw=ImageDraw.Draw(image)
        draw.rectangle((0,80,40,220),fill="#ff0000")
        draw.rectangle((860,80,899,220),fill="#0055ff")
        framed,mode=frame_scene(image,(640,360))
        self.assertEqual(mode,"composition-preserved")
        for left,right in [(0,571),(69,640)]:
            strip=framed.crop((left,150,right,211))
            self.assertIn((255,0,0),list(strip.getdata()))
            self.assertIn((0,85,255),list(strip.getdata()))

    def test_review_preserves_narration_and_flags_repeat(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            photo=root/"sample.png"
            Image.new("RGB",(640,640),"purple").save(photo)
            plan=[{"subject":"Vessel","narration":"Ship on the horizon."},
                  {"subject":"Star","narration":"Follow the sky."}]
            stats=make_scene_review([photo,photo],plan,root,(1920,1080))
            report=json.loads((root/"scene-review.json").read_text())
            self.assertEqual(report["scenes"][1]["possible_duplicate_of"],[1])
            self.assertEqual(report["scenes"][1]["narration"],"Follow the sky.")
            self.assertEqual(stats["protected_frames"],2)
            self.assertTrue((root/"scene-review.jpg").stat().st_size>1000)
