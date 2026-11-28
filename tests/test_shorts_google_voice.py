import base64
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
import soundfile as sf
import shorts_google_voice as g

class ContinuousVoiceTests(unittest.TestCase):
    def fixture(self,lang="en"):
        lines=["We tell a story about early humans."]*8 if lang=="en" else ["मनुष्य की कहानी बहुत पुरानी है।"]*8
        # Synthetic signal, for offline boundary tests only. Never publish it.
        t=np.arange(4*g.RATE)/g.RATE
        one=(.2*np.sin(2*np.pi*190*t)).astype(np.float32)
        one[:int(.2*g.RATE)]=0
        one[-int(.2*g.RATE):]=0
        samples=np.tile(one,8)
        report={"transcript":" ".join(lines),"extra_speech":False,
                "scenes":[{"id":i,"heard":line,"start":4*i+.2,"end":4*i+3.8}
                          for i,line in enumerate(lines)]}
        return lines,samples,report

    def test_full_track_one_tts_and_one_alignment_request_each_language(self):
        for lang in ("en","hi"):
            with self.subTest(lang=lang), tempfile.TemporaryDirectory() as temp:
                lines,samples,report=self.fixture(lang)
                pcm=(samples*32767).astype("<i2").tobytes()
                audio=[{"inlineData":{"mimeType":"audio/L16;rate=24000",
                                       "data":base64.b64encode(pcm).decode()}}]
                with patch.object(g,"request",side_effect=[audio,[{"text":json.dumps(report)}]]) as ask:
                    times,meta=g.render([{"narration":line} for line in lines],lang,temp)
                self.assertEqual(ask.call_count,2)
                self.assertEqual(ask.call_args_list[0].args[0],g.MODEL)
                self.assertIn("\n\n".join(lines),ask.call_args_list[0].args[1]["contents"][0]["parts"][0]["text"])
                self.assertEqual(meta["tts_requests"],1)
                full,rate=sf.read(Path(temp)/f"narration_{lang}.wav",dtype="int16")
                parts=[sf.read(Path(temp)/f"{lang}_{i}.wav",dtype="int16")[0] for i in range(8)]
                self.assertEqual(rate,g.RATE)
                np.testing.assert_array_equal(np.concatenate(parts)[:len(full)],full)
                self.assertAlmostEqual(sum(times),32,places=2)
                self.assertTrue(all(abs(t*24-round(t*24))<1e-6 for t in times))

    def test_reject_missing_words_and_wrong_scene_order(self):
        lines,samples,report=self.fixture()
        report["transcript"]="missing narration"
        with self.assertRaises(g.VoiceUnavailable):g.split_aligned(samples,lines,report)
        lines,samples,report=self.fixture()
        report["scenes"][2]["id"]=3
        with self.assertRaises(g.VoiceUnavailable):g.split_aligned(samples,lines,report)

    def test_reject_no_quiet_cut(self):
        lines,samples,report=self.fixture()
        samples[:]=.3
        with self.assertRaises(g.VoiceUnavailable):g.split_aligned(samples,lines,report)

    def test_google_failure_uses_kokoro_not_edge_or_mixed_track(self):
        import shorts_bilingual as b
        lines,samples,_=self.fixture("hi")
        with tempfile.TemporaryDirectory() as temp, patch.object(b,"OUT",Path(temp)), \
             patch.dict("os.environ",{"SHORTS_VOICE_PROVIDER":"google"}), \
             patch.object(g,"render",side_effect=g.VoiceUnavailable("quota")), \
             patch("shorts_pipeline.synthesize",return_value=iter([samples[:4*g.RATE]]*8)) as kokoro, \
             patch.object(b,"synthesize_hindi",side_effect=AssertionError("Do not mix providers")):
            (Path(temp)/"narration_hi.wav").write_bytes(b"rejected")
            result=b.voices({"hi":{"beats":[{"narration":line} for line in lines]}},("hi",))
            self.assertEqual(kokoro.call_count,1)
            self.assertEqual(len(result["hi"]),8)
            meta=json.loads((Path(temp)/"voice_provider_hi.json").read_text())
            self.assertEqual(meta["provider"],"kokoro")
            self.assertFalse((Path(temp)/"narration_hi.wav").exists())

if __name__=="__main__":unittest.main()
