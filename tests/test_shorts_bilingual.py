import unittest
from unittest.mock import patch
from shorts_bilingual import validate_script

class ShortsTests(unittest.TestCase):
    def test_hindi_required(self):
        beat={"narration":"English only","image_prompt":"cup","action":"water flows"}
        with self.assertRaises(ValueError):
            validate_script({"visual_bible":"consistent cup","beats":[beat]*6},"hi")

    def test_valid_hindi(self):
        beat={"narration":"पानी नीचे जाता है","image_prompt":"cup","action":"water flows"}
        self.assertEqual(len(validate_script({"visual_bible":"consistent cup","beats":[beat]*6},"hi")),6)

    def test_no_missing_action(self):
        with self.assertRaises(ValueError):
            validate_script({"visual_bible":"consistent cup","beats":[{"narration":"hello","image_prompt":"cup"}]*6},"en")

    def test_hindi_provider_failure_replaces_full_track(self):
        import tempfile
        from pathlib import Path
        import numpy as np
        import soundfile as sf
        import shorts_bilingual as b
        beats = [{"narration":"पानी नीचे जाता है"}] * 6
        samples = np.full(24_000 * 4, .1, dtype=np.float32)
        original_run = b.run
        with tempfile.TemporaryDirectory() as folder, patch.object(b,"OUT",Path(folder)), \
                patch.object(b,"synthesize_hindi",side_effect=[None,b.HindiVoiceUnavailable()]), \
                patch.object(b,"run",side_effect=lambda *args:sf.write(args[-1],-samples,24_000)
                             if "-af" not in args else original_run(*args)), \
                patch("shorts_pipeline.synthesize",return_value=iter([samples]*6)) as synthesize:
            result = b.voices({"hi":{"beats":beats}}, ("hi",))
            synthesize.assert_called_once_with(beats,lang="hi")
            self.assertGreater(sf.read(Path(folder)/"hi_0.wav")[0][0],0)
            self.assertGreaterEqual(sum(result["hi"]),24)

    def test_retry_only_failed_shots(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from shorts_production import generate_motion
        calls=[]
        def generate(images,plan,pending,out,portrait):
            calls.append(pending)
            return {i:Path(str(i)) for i in pending if i==0 or len(calls)>1}
        with TemporaryDirectory() as d:
            result=generate_motion({0:None,1:None},{0:{"single_action":"move"},1:{"single_action":"move"}},Path(d),"hi",generate,lambda p:None)
        self.assertEqual(calls,[[0,1],[1]])
        self.assertEqual(set(result),{0,1})
