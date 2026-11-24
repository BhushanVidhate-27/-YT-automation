import unittest
from animated_stage import SETS,choose_set,frame,verified
from speech_timing import hindi_visemes


class AnimatedStageTests(unittest.TestCase):
    def test_all_sets_are_opaque_and_move_without_actor(self):
        for kind in SETS:
            shot={"stage_set":kind,"source_scene":1}
            self.assertTrue(verified(shot),kind)
            a=frame(shot,0)
            self.assertEqual(a.getextrema()[-1],(255,255))
            self.assertEqual(a.tobytes(),frame(shot,0).tobytes())
        self.assertEqual(choose_set({"environment":"a forest at dusk"}),"forest")

    def test_hindi_predicted_visemes_respect_word_boundaries(self):
        events=hindi_visemes([{"text":"पानी","start":1,"end":1.6}],lambda word:("p","a","n","i"))
        self.assertEqual(events[0]["shape"],"closed")
        self.assertEqual(events[-1]["shape"],"wide")
        self.assertEqual(events[0]["start"],1)
        self.assertEqual(events[-1]["end"],1.6)
