import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PIL import Image

import kaggle_motion


class KaggleMotionTests(unittest.TestCase):
    def test_only_one_short_unlabeled_shot_per_scene_within_budget(self):
        shots = [
            dict(source_scene=0, duration_seconds=5, overlay_type="chapter"),
            dict(source_scene=0, duration_seconds=4),
            dict(source_scene=0, duration_seconds=4),
            dict(source_scene=1, duration_seconds=5.1),
            dict(source_scene=2, duration_seconds=4),
            dict(source_scene=3, duration_seconds=5),
        ]
        self.assertEqual(kaggle_motion.select_shots(shots, {0, 1, 2}), {0: 1})

    def test_spreads_motion_without_consecutive_shots(self):
        shots = [dict(source_scene=i, duration_seconds=4) for i in range(20)]
        selected = kaggle_motion.select_shots(shots, set(range(20)))
        self.assertEqual(list(selected.values()), [0, 2, 4, 6])
        self.assertEqual(kaggle_motion.spread_scenes({2, 4, 6, 8, 10}), [2, 6, 10])

    def test_private_gpu_job_and_output(self):
        with TemporaryDirectory() as root:
            root = Path(root)
            image = root / "still.jpg"
            Image.new("RGB", (640, 360)).save(image)
            output = root / "result"
            commands = []

            def cli(command, **kwargs):
                commands.append(command[2])
                if command[2] == "status" and len(commands)==1:
                    raise subprocess.CalledProcessError(1,command,stderr="404 not found")
                if command[2] == "push":
                    work = Path(command[4])
                    metadata = json.loads((work / "kernel-metadata.json").read_text())
                    self.assertTrue(metadata["is_private"])
                    self.assertTrue(metadata["enable_gpu"])
                    worker = (work / "worker.py").read_text()
                    compile(worker, "worker.py", "exec")
                    self.assertNotIn("fake-token", worker)
                if command[2] == "output":
                    (Path(command[5]) / "motion-0.mp4").touch()
                return subprocess.CompletedProcess(command, 0, 'job has status "COMPLETE"')

            with patch.dict(os.environ, KAGGLE_NOTEBOOK_OWNER="owner", KAGGLE_API_TOKEN="fake-token"), \
                    patch("kaggle_motion.subprocess.run", side_effect=cli):
                result = kaggle_motion.generate([image], [{"single_action": "Water flows"}],
                                                [0], output)
                self.assertEqual(list(result), [0])
                self.assertEqual(result[0].relative_to(output).name, "motion-0.mp4")
            self.assertEqual(commands, ["status", "push", "status", "output"])

    def test_missing_credentials_skips_provider(self):
        with patch.dict(os.environ, clear=True), patch("kaggle_motion.subprocess.run") as cli:
            self.assertEqual(kaggle_motion.generate([], [], [0], Path("unused")), {})
        cli.assert_not_called()

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_motion_encode_and_short_input_fallback(self):
        with TemporaryDirectory() as root:
            source, target = (Path(root) / name for name in ("source.mp4", "target.mp4"))
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "testsrc2=size=320x180:rate=16", "-t", "2", str(source)], check=True)
            cfg = {"width": 1280, "height": 720, "fps": 24}
            self.assertTrue(kaggle_motion.render(source, target, 1.5, cfg))
            self.assertFalse(kaggle_motion.render(source, target, 4, cfg))
            self.assertFalse(target.exists())
