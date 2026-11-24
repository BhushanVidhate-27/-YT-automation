"""Offline checks for independently animated world layers."""
import unittest
from animated_environment import frame,scene_kind,motion_verified


class EnvironmentAnimationTests(unittest.TestCase):
    def test_world_moves_without_camera_or_character(self):
        for kind in ("rain","snow","embers","sparks","leaves","dust"):
            self.assertNotEqual(frame(kind,0).tobytes(),frame(kind,12).tobytes())

    def test_scene_specific_environment(self):
        self.assertEqual(scene_kind({"single_action":"rain falls over a river"}),"rain")
        self.assertEqual(scene_kind({"single_action":"torch flames burn"}),"embers")
        self.assertTrue(motion_verified({"single_action":"wind in the forest"}))


if __name__=="__main__":
    unittest.main()
