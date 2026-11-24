"""Real bilingual CPU-media integration test; no live service or upload."""
import subprocess
import json
import tempfile
import unittest
from pathlib import Path
from speech_actor import composite
from performance_media import rendered_motion, measured_captions, add_sound_cues
from captioning import validate_srt
from production_standards import validate_video


class BilingualFilmTests(unittest.TestCase):
    def test_rendered_audio_and_video_meet_production_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            base=root/"base.mp4"
            subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi",
                "-i","color=c=#334455:s=1280x720:r=24","-t","4",
                "-c:v","libx264","-pix_fmt","yuv420p",str(base)],check=True,timeout=30)
            for lang,text in (("en","The gate opened."),("hi","दरवाज़ा खुल गया।")):
                clip=root/(lang+"_clip.mp4")
                out=root/(lang+".mp4")
                audio=root/(lang+".wav")
                subprocess.run(["ffmpeg","-v","error","-y","-f","lavfi",
                    "-i","sine=frequency=220:sample_rate=24000","-t","4",
                    str(audio)],check=True,timeout=30)
                shot={"source_scene":0,"start_seconds":0,"sfx_cue":"reveal",
                      "animated_stage":True,"stage_set":"interior","interaction":"open_door",
                      "language":lang,"beat":0}
                composite(base,clip,4,root/(lang+"_frames"),
                          energies=[.6,.2,.9,0]*12,shot=shot,mouth_shapes=["round","wide","closed"]*16)
                video=json.loads(subprocess.check_output(["ffprobe","-v","error",
                    "-select_streams","v:0","-show_entries",
                    "stream=color_space,color_primaries,color_transfer,color_range,profile",
                    "-of","json",str(clip)],text=True))["streams"][0]
                for field in ("color_space","color_primaries","color_transfer"):
                    self.assertEqual(video.get(field),"bt709",f"{lang} actor clip: {field}")
                self.assertEqual(video.get("color_range"),"tv")
                self.assertEqual(video.get("profile"),"High")
                mixed,count=add_sound_cues(audio,[shot],root/(lang+"_mix.wav"))
                self.assertEqual(count,1)
                subprocess.run(["ffmpeg","-v","error","-y","-i",str(clip),"-i",str(mixed),
                    "-c:v","copy","-c:a","aac","-movflags","+faststart","-shortest",
                    str(out)],check=True,timeout=30)
                result=validate_video(out,4)
                self.assertEqual(result["video_codec"],"h264")
                metrics=rendered_motion(clip)
                self.assertGreater(metrics["changed_fraction"],.4)
                self.assertEqual(metrics["black_frame_fraction"],0)
                srt,_=measured_captions([[text]],[4],root/(lang+".srt"))
                self.assertEqual(validate_srt(srt,4)["caption_count"],1)
