"""Keep the Shorts speech fitting boundary safe without a provider."""
import math
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import soundfile as sf
import shorts_bilingual as bilingual
from shorts_timing import FPS

RATE = 24_000
DURATIONS = [5.575, 5.5, 6.0, 5.925, 5.125, 5.9, 5.9, 6.25]


class ReleaseVoiceTimingTests(unittest.TestCase):
    def fixture(self, root, last=DURATIONS[-1]):
        paths = []
        for i, seconds in enumerate([*DURATIONS[:-1], last]):
            p = root / f"hi_{i}.wav"
            t = np.arange(round(RATE * seconds)) / RATE
            sf.write(p, .20 * np.sin(2 * math.pi * 211 * t), RATE)
            paths.append(p)
        return paths

    @unittest.skipUnless(shutil.which("ffmpeg"), "requires FFmpeg")
    def test_production_boundary_passes_with_intact_audio_and_frame_grid(self):
        with tempfile.TemporaryDirectory() as root:
            paths = self.fixture(Path(root))
            timeline = bilingual.fit_voice_timeline(paths, "hi")
            self.assertEqual(len(timeline), 8)
            self.assertTrue(24 <= sum(timeline) <= 59)
            self.assertEqual(timeline[-1], 5)
            for p, seconds in zip(paths, timeline):
                y, rate = sf.read(p, dtype="float32")
                self.assertEqual(rate, RATE)
                self.assertEqual(len(y), round(seconds * RATE))
                self.assertAlmostEqual(seconds * FPS, round(seconds * FPS))
            self.assertGreater(float(np.max(np.abs(y[-RATE // FPS:]))), .1)

    def test_simulated_small_ffmpeg_overrun_retains_the_final_sample(self):
        with tempfile.TemporaryDirectory() as root:
            paths = self.fixture(Path(root))
            def drift(*args):
                # Distinct final sample detects a truncating implementation.
                out = np.full(5 * RATE + 75, .05, dtype=np.float32)
                out[-1] = .42
                sf.write(args[-1], out, RATE)
            with patch.object(bilingual, "run", side_effect=drift):
                timeline = bilingual.fit_voice_timeline(paths, "hi")
            np.testing.assert_allclose(timeline, [5] * 8)
            y, _ = sf.read(paths[-1], dtype="float32")
            self.assertAlmostEqual(float(y[-1]), .42, places=4)

    def test_rejects_audio_that_genuinely_exceeds_maximum_tempo(self):
        with tempfile.TemporaryDirectory() as root:
            paths = self.fixture(Path(root), last=6.26)
            with self.assertRaisesRegex(ValueError, "five-second"):
                bilingual.fit_voice_timeline(paths, "hi")
            self.assertEqual(sf.info(paths[-1]).frames, round(6.26 * RATE))

    def test_rejects_an_overrun_larger_than_one_frame(self):
        with tempfile.TemporaryDirectory() as root:
            paths = self.fixture(Path(root))
            def large_drift(*args):
                sf.write(args[-1], np.full(5 * RATE + RATE // FPS + 1, .08), RATE)
            with patch.object(bilingual, "run", side_effect=large_drift), \
                    self.assertRaisesRegex(ValueError, "without truncation"):
                bilingual.fit_voice_timeline(paths, "hi")
            self.assertEqual(sf.info(paths[0]).frames, round(DURATIONS[0] * RATE))
