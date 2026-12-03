import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

from shorts_caption_styles import write_styled_captions

SRT="1\n00:00:00,000 --> 00:00:01,950\nA Roman cook made ice.\n\n2\n00:00:01,950 --> 00:00:04,000\nBut not in a fridge!\n"
HINDI="1\n00:00:00,000 --> 00:00:03,000\nबर्फ़ कैसे बनी, यह देखिए।\n"


class CaptionStyleTests(unittest.TestCase):
    def render(self, text, profile, lang="en", title=""):
        with TemporaryDirectory() as td:
            srt,ass=Path(td)/"captions.srt",Path(td)/"styled.ass"
            srt.write_text(text)
            selected=write_styled_captions(srt,ass,lang=lang,profile=profile,title=title)
            self.assertEqual(srt.read_text(),text)
            return selected,ass.read_text()

    def test_auto_and_three_real_profiles(self):
        self.assertEqual(self.render(SRT,"auto")[0],"punchline")
        self.assertEqual(self.render(SRT.replace("!","."),"auto")[0],"clean")
        self.assertEqual(self.render(HINDI,"boxed","hi")[0],"boxed")
        dense=SRT.replace("A Roman cook made ice.","The ancient kitchen held a surprisingly elaborate technique.").replace("But not in a fridge!","A small set of clay containers made the cooling technique practical.")
        self.assertEqual(self.render(dense,"auto")[0],"boxed")

    def test_timing_and_highlight_only_last_phrase(self):
        profile,out=self.render(SRT,"punchline")
        rows=[line for line in out.splitlines() if line.startswith("Dialogue:")]
        self.assertEqual(len(rows),2)
        self.assertIn("0:00:00.00,0:00:01.95,Narration",rows[0])
        self.assertIn("0:00:01.95,0:00:04.00,Payoff",rows[1])
        _,out=self.render(SRT,"clean")
        self.assertNotIn(",Payoff,,",out)
        self.assertIn("64,144,214",out)

    def test_hindi_is_preserved_and_markup_is_neutralized(self):
        _,out=self.render(HINDI,"boxed","hi")
        self.assertIn("Noto Sans Devanagari",out)
        self.assertIn("बर्फ़ कैसे बनी",out)
        _,out=self.render(SRT.replace("A Roman cook made ice.",r"{\pos(0,0)} Roman ice"),"clean")
        self.assertNotIn(r"{\pos",out)

    def test_rejects_overlaps_and_unknown_profile(self):
        with self.assertRaises(ValueError):
            self.render(SRT.replace("01,950 --> 00:00:04,000","01,900 --> 00:00:04,000"),"clean")
        with self.assertRaises(ValueError):
            self.render(SRT,"not-a-style")

    @unittest.skipUnless(shutil.which("ffmpeg"),"requires FFmpeg")
    def test_styled_file_actually_renders(self):
        with TemporaryDirectory() as td:
            srt,ass=Path(td)/"captions.srt",Path(td)/"styled.ass"
            srt.write_text(HINDI)
            write_styled_captions(srt,ass,lang="hi",profile="boxed")
            output=Path(td)/"preview.rgb"
            subprocess.run(["ffmpeg","-hide_banner","-v","error","-f","lavfi","-i","color=black:s=720x1280:d=0.1",
                            "-vf",f"subtitles={ass}","-pix_fmt","rgb24","-frames:v","1","-threads","1",
                            "-f","rawvideo",str(output)],check=True,timeout=30)
            self.assertGreater(max(output.read_bytes()),100)
