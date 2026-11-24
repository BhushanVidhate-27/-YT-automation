"""Render a real moving actor + world with FFmpeg in CI."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from speech_actor import composite


class RealRenderSmokeTests(unittest.TestCase):
    def test_actor_world_ffmpeg_composite_is_playable(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            background=root/"background.mp4"
            output=root/"animated.mp4"
            subprocess.run([
                "ffmpeg","-hide_banner","-loglevel","error","-y",
                "-f","lavfi","-i","color=c=#334455:s=1280x720:r=24",
                "-t","1","-c:v","libx264","-pix_fmt","yuv420p",
                str(background)
            ],check=True,timeout=40)
            composite(background,output,1,root/"frames",
                      energies=[0.8,0.2,0.0,0.9]*3,
                      action="point",shot={"single_action":"I pull the lever","interaction":"pull_lever","animated_stage":True,"stage_set":"interior"},
                      start_seconds=0,side="left")
            info=subprocess.run([
                "ffprobe","-v","error","-show_entries",
                "format=duration","-of","json",str(output)
            ],capture_output=True,text=True,check=True,timeout=20)
            duration=float(json.loads(info.stdout)["format"]["duration"])
            self.assertGreater(duration,0.8)
            self.assertLess(duration,1.2)
            self.assertGreater(output.stat().st_size,10000)


if __name__=="__main__":
    unittest.main()
