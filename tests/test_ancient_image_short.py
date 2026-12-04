import copy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from PIL import Image, ImageDraw
from ancient_image_short import brief, graphic, generate, prompt, render

FIXTURE=Path(__file__).resolve().parents[1]/"creative/ancient-image-short/hypocaust-hi.json"


def invented_test_pattern(size=(400,640)):
    # A test input only; never used as episode art.
    im=Image.new("RGB",size,"#eed")
    d=ImageDraw.Draw(im)
    d.rectangle((20,20,size[0]-80,size[1]-200),fill="#73302a")
    f=io.BytesIO()
    im.save(f,format="JPEG")
    return f.getvalue()


class AncientImageTest(unittest.TestCase):
    def setUp(self):
        self.b=brief(json.loads(FIXTURE.read_text(encoding="utf-8")))

    def test_evidence_required_on_every_beat(self):
        for refs in ([],["fake"]):
            b=copy.deepcopy(self.b);b["beats"][0]["sources"]=refs
            with self.assertRaisesRegex(ValueError,"source IDs"):
                brief(b)

    def test_real_model_adapter_is_bounded_and_requires_free_approval(self):
        runs=[]
        def fake(q,a,t):
            runs.append(q)
            return invented_test_pattern()
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/"art"
            with patch.dict("os.environ",{"ANCIENT_IMAGE_FREE_CONFIRMED":"false"}):
                with self.assertRaisesRegex(ValueError,"free allocation"):
                    generate(self.b,root,ask=fake)
            self.assertFalse(runs)
            with patch.dict("os.environ",{"ANCIENT_IMAGE_FREE_CONFIRMED":"true"}):
                generate(self.b,root,ask=fake)
            self.assertEqual(len(runs),len(self.b["beats"]))
            self.assertEqual(len(list(root.glob("*.jpg"))),4)
            self.assertTrue(all(self.b["style"] in call for call in runs))
            self.assertEqual(runs[0],prompt(self.b,self.b["beats"][0]))

    def test_blank_art_refused(self):
        f=io.BytesIO()
        Image.new("RGB",(400,600),"white").save(f,format="JPEG")
        with self.assertRaisesRegex(ValueError,"Blank|blank"):
            graphic(f.getvalue())
