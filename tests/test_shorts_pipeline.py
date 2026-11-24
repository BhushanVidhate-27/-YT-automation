import tempfile
import unittest
from pathlib import Path
import numpy as np
import shorts_pipeline as short


class ShortsTests(unittest.TestCase):
    def test_mechanism_states(self):
        e=short.load_episode()
        self.assertEqual(len(e["beats"]),9)
        self.assertGreater(short.state_at("normal",1)[0],480)
        self.assertLess(short.state_at("threshold",1)[0],480)
        self.assertTrue(short.state_at("drain",.5)[4])
        self.assertFalse(short.state_at("break",1)[4])
        self.assertEqual(short.state_at("payoff",1)[1],0)

    def test_frames_show_water_moving_not_only_text(self):
        e=short.load_episode()
        beat=e["beats"][5]
        a=np.asarray(short.draw_frame(beat,.1,5,9))[410:800,130:550]
        b=np.asarray(short.draw_frame(beat,.9,5,9))[410:800,130:550]
        self.assertGreater(np.mean(np.abs(a.astype(float)-b.astype(float))),8)

    def test_real_portrait_encode_and_timing(self):
        e=short.load_episode()
        with tempfile.TemporaryDirectory() as td:
            samples=[.1*np.sin(2*np.pi*220*np.arange(12000)/short.RATE) for _ in e["beats"]]
            r=short.render(e,td,samples,width=360,height=640,fps=12,test=True)
            self.assertEqual((r["width"],r["height"]),(360,640))
            self.assertEqual(r["video_codec"],"h264")
            self.assertTrue(r["test_only"])
            self.assertTrue((Path(td)/"contact.jpg").exists())
            self.assertEqual(len(r["timeline"]),9)
            for prev,nxt in zip(r["timeline"],r["timeline"][1:]):
                self.assertEqual(prev["end"],nxt["start"])
            with self.assertRaisesRegex(ValueError,"Synthetic tests"):
                short.deliver_preview(td,"123")
