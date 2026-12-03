import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import shorts_bilingual as bilingual
from shorts_caption_styles import write_styled_captions
import shorts_production as production
import shorts_stages as stages


class ShortsDeliveryEncoding(unittest.TestCase):
    def test_encoder_checkpoint_invalidates_only_stale_final_edit(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(stages,"OUT",Path(folder)), patch.dict(os.environ,{"GITHUB_RUN_ID":"123","SHORTS_RESUME_RUN_ID":""}):
            with patch.object(stages,"outputs",side_effect=lambda stage:[Path(folder)/stage]):
                calls=[]
                def render(stage):
                    calls.append(stage)
                    (Path(folder)/stage).write_text("ready")
                for stage in ("kaggle","edit"):
                    stages.checkpoint(stage,lambda:render(stage))
                f=Path(folder)/"stage_checkpoints.json"
                checkpoint=json.loads(f.read_text())
                checkpoint["edit"].pop("encoding_version")
                f.write_text(json.dumps(checkpoint))
                for stage in ("kaggle","edit","edit"):
                    stages.checkpoint(stage,lambda:render(stage))
                self.assertEqual(calls,["kaggle","edit","edit"])

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),"requires FFmpeg")
    def test_real_full_range_source_is_encoded_for_portrait_delivery(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            source=root/"full_range.mp4"
            mixed=root/"audio.wav"
            listing=root/"concat.txt"
            srt=root/"captions.srt"
            output=root/"delivery.mp4"
            subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i",
                "testsrc2=size=144x256:rate=24:duration=25","-c:v","libx264","-pix_fmt","yuv420p",
                "-color_range","pc",str(source)],check=True,timeout=45)
            subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi","-i",
                "sine=frequency=440:sample_rate=24000:duration=25",str(mixed)],check=True,timeout=45)
            listing.write_text("file 'full_range.mp4'\n")
            srt.write_text("1\n00:00:00,000 --> 00:00:02,000\nEncoding check\n")
            styled=root/"captions.ass"
            write_styled_captions(srt,styled,lang="en",profile="punchline")
            bilingual.encode_short_delivery(listing,mixed,srt,output,styled_captions=styled)
            production.verify_final(output,25)
            report=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json",str(output)]))
            video=next(x for x in report["streams"] if x["codec_type"]=="video")
            self.assertEqual(video["color_range"],"tv")
            self.assertEqual(video["avg_frame_rate"],"24/1")
