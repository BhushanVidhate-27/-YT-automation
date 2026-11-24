import unittest
from types import SimpleNamespace
from speech_timing import kokoro_events, edge_word, mouth_frames, shift_events
from speech_actor import draw_actor


class Durations:
    def tolist(self):
        return [4,4,8,3]


class SpeechTimingTests(unittest.TestCase):
    def test_model_duration_visemes(self):
        result=SimpleNamespace(phonemes="mo",pred_dur=Durations(),
            tokens=[SimpleNamespace(text="mo",start_ts=.025,end_ts=.325)])
        data=kokoro_events(result,{"m":1,"o":2},.5)
        self.assertEqual([x["shape"] for x in data["visemes"]],["closed","round"])
        self.assertAlmostEqual(data["visemes"][1]["start"],.125)
        self.assertEqual(data["words"][0]["text"],"mo")

    def test_edge_boundary_ticks(self):
        word=edge_word({"type":"WordBoundary","offset":2500000,"duration":5000000,"text":"नमस्ते"})
        self.assertEqual(word,{"start":.25,"end":.75,"text":"नमस्ते"})
        self.assertIsNone(edge_word({"type":"SentenceBoundary"}))
        self.assertEqual(shift_events([word],1,2)[0]["start"],1.25)

    def test_mouth_shapes_and_sampling(self):
        frames=mouth_frames([{"start":0,"end":.25,"shape":"round"}],1)
        self.assertEqual(frames[:3],["round"]*3)
        self.assertIsNone(frames[-1])
        self.assertNotEqual(draw_actor(4,energy=.8,mouth_shape="round").tobytes(),
                            draw_actor(4,energy=.8,mouth_shape="wide").tobytes())
