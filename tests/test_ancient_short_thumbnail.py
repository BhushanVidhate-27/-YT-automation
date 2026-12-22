import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from PIL import Image, ImageDraw
from ancient_short_thumbnail import SIZE, add_label, assemble, bounds, checked_label, choose, crop_box


def art(color):
    im=Image.new("RGB",(512,512),"#ece0be")
    d=ImageDraw.Draw(im)
    d.ellipse((130,130,344,350),fill=color,outline="#161120",width=18)
    return im


class ThumbnailTests(unittest.TestCase):
    def test_bad_subject_boxes_refused(self):
        for b in ([0,0,1,1.4],[.5,.5,.51,.9],[0,"bad",.5,1],[0,float("nan"),.5,1]):
            with self.assertRaises(ValueError):
                bounds(b)

    def test_subject_safe_portrait_crop_or_uncropped_fallback(self):
        im=art("#eb4a40")
        self.assertIsNotNone(crop_box(im.size,(.29,.22,.68,.78)))
        self.assertIsNone(crop_box(im.size,(.10,.22,.92,.78)))
        self.assertEqual(assemble(im,(.29,.22,.68,.78))[0].size,SIZE)
        self.assertIn("full scene retained",assemble(im,(.1,.22,.92,.78))[1])

    def test_spoiler_excluded_and_visible_hook_wins(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            for i,c in enumerate(("#bf483a","#0070ae","#76117a"),1):
                art(c).save(root/f"{i:02}.jpg")
            beats=[{"thumbnail":{"role":role,"subject_box":[.25,.22,.7,.75]}} for role in ("proof","hook","spoiler")]
            audit=[{"start_ms":i*4000,"end_ms":(i+1)*4000} for i in range(3)]
            report=choose(beats,audit,root,root)
            self.assertEqual(report["selection"]["beat"],2)
            self.assertEqual(report["selection"]["suggested_video_frame_ms"],5600)
            self.assertFalse(report["publish_allowed"])
            self.assertFalse(report["candidates"][2]["eligible"])
            with Image.open(root/"thumbnail.jpg") as thumbnail:
                self.assertEqual(thumbnail.size,SIZE)

    def test_unreadable_hook_does_not_win_or_force_a_thumbnail(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            Image.new("RGB",(512,512),"#111").save(root/"01.jpg")
            art("#b93e2a").save(root/"02.jpg")
            beats=[{"thumbnail":{"role":"hook"}},{"thumbnail":{"role":"proof"}}]
            audit=[{"start_ms":i*4000,"end_ms":(i+1)*4000} for i in range(2)]
            r=choose(beats,audit,root,root)
            self.assertEqual(r["selection"]["beat"],2)
            self.assertFalse(r["candidates"][0]["eligible"])
            self.assertEqual(json.loads((root/"thumbnail-report.json").read_text())["status"],"suggested_thumbnail")

    def test_label_length_and_phone_composition(self):
        self.assertEqual(checked_label("गरम फ़र्श कैसे?"),"गरम फ़र्श कैसे?")
        for bad in ("Wow", "This has far too many words", "Not  Two", "A\n B"):
            with self.assertRaisesRegex(ValueError,"thumbnail label"):
                checked_label(bad)
        im=art("#ae3030")
        base,_=assemble(im,(.29,.22,.68,.78))
        labeled,_=add_label(im,(.29,.22,.68,.78),"Warm floor?")
        self.assertEqual(labeled.size,SIZE)
        self.assertNotEqual(labeled.tobytes(),base.tobytes())
