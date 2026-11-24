"""Regression tests for speech-driven performance and action selection."""
import unittest
from speech_actor import draw_actor,action_for_shot


class SpeechActorTests(unittest.TestCase):
    def test_mouth_opens_with_voice_activity(self):
        silent=draw_actor(8,energy=0)
        speaking=draw_actor(8,energy=0.9)
        self.assertNotEqual(silent.tobytes(),speaking.tobytes())

    def test_distinct_actions_animate_differently(self):
        walk=draw_actor(8,energy=0.5,action="walk")
        point=draw_actor(8,energy=0.5,action="point")
        self.assertNotEqual(walk.tobytes(),point.tobytes())

    def test_action_comes_from_storyboard(self):
        self.assertEqual(action_for_shot({"single_action":"stickman runs to escape"}),"run")
        self.assertEqual(action_for_shot({"single_action":"stickman points at a gate"}),"point")
        self.assertEqual(action_for_shot({"single_action":"stickman explains the clue"}),"point")


if __name__=="__main__":
    unittest.main()
