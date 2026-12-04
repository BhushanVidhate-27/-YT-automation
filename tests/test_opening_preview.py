import json
import math
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw
from opening_preview import opening_lengths,render_opening

class OpeningPreviewTests(unittest.TestCase):
    def test_image_cap_and_duration(self):
        self.assertEqual(opening_lengths([16,10,12,9]),[16,10,4])
        self.assertEqual(opening_lengths([31,2]),[30])
        for timings in ([5,5,5,5,5,5],[20],[-1,40],[float("nan"),40]):
            with self.subTest(timings=timings),self.assertRaises(ValueError):
                opening_lengths(timings)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"FFmpeg is required")
    def test_actual_opening_mp4_and_editable_asset_bundle(self):
        import documentary_v2 as doc
        import production_standards as standards
        with tempfile.TemporaryDirectory() as directory:
            out=Path(directory)
            work=out/"scenes"
            work.mkdir()
            wav=out/"voice.wav"
            subprocess.run(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i",
                "sine=frequency=220:sample_rate=24000","-t","42",str(wav)],check=True,timeout=20)
            images=[]
            for idx in range(2):
                art=Image.new("RGB",(1280,720),("#232a47","#134553")[idx])
                canvas=ImageDraw.Draw(art)
                for x in range(0,1280,44):
                    canvas.line((x,0,1280-x,720),fill="#ffcf7f",width=5)
                art_path=work/f"source_{idx}.jpg"
                art.save(art_path,quality=94)
                images.append(art_path)
            plan=[dict(index=i+1,subject=f"Topic {i}",narration=f"Voice {i}") for i in range(3)]
            edit=[{"camera":"push_in","overlay_type":"none","shot_kind":"illustration",
                   "transition":"cut"} for _ in plan]
            def generate(selected, topic):
                self.assertEqual(len(selected),2)
                return images,{0,1},[],0
            with patch.object(doc,"OUT",out),patch.object(doc,"WORK",work),patch.dict("os.environ",
                 {"VIDEO_WIDTH":"1280","VIDEO_HEIGHT":"720","VIDEO_RENDERER":"ffmpeg",
                  "ENTERTAINMENT_MODE":"false","EXPLAINER_MODE":"false","ENABLE_STICKMAN_PILOT":"false"}):
                render_opening(out,wav,[18,18,6],["a","b","c"],plan,edit,standards.policy(),
                               "Test",generate,doc.render_language)
            report=json.loads((out/"opening_report.json").read_text())
            self.assertAlmostEqual(report["seconds"],30,places=1)
            self.assertEqual(report["scenes"],2)
            self.assertTrue((out/"documentary_opening.mp4").stat().st_size>50000)
            with zipfile.ZipFile(out/"opening-hyperframes.zip") as archive:
                self.assertEqual(set(archive.namelist()),{"index.html","assets/scene_000.jpg",
                    "assets/scene_001.jpg","opening_narration.wav"})
