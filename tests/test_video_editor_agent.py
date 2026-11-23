import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
import video_editor_agent as e


class EditorAgentTests(unittest.TestCase):
    def test_invalid_commands_are_replaced_with_safe_enums(self):
        decisions = e.normalize_edit({"edits": [{
            "index": 0, "camera": "system('rm -rf /')",
            "shot_type": "unknown", "transition": "execute",
            "overlay_type": "chapter", "overlay_text": "Origins"
        }]}, 2)
        self.assertEqual(decisions[0]["camera"], "push_in")
        self.assertEqual(decisions[0]["shot_type"], "illustration")
        self.assertEqual(decisions[0]["transition"], "cut")
        self.assertEqual(decisions[0]["overlay_text"], "Origins")
        self.assertEqual(decisions[1]["overlay_type"], "none")

    def test_every_camera_emits_valid_filter(self):
        for camera in e.CAMERA_TYPES:
            value = e.camera_filter(camera, 200)
            self.assertIn("zoompan=", value)
            self.assertIn("1280x720", value)

    def test_editor_caches_decisions(self):
        calls = [0]
        def ask(_):
            calls[0] += 1
            return {"edits": [{"index": 0, "camera": "pan_left",
                               "overlay_type": "none", "shot_type": "illustration"}]}
        with tempfile.TemporaryDirectory() as folder:
            a = e.plan_edit("Ancient history", ["An event occurred."],
                            [{"image_prompt": "Historical illustration"}], ask, folder)
            b = e.plan_edit("Ancient history", ["An event occurred."],
                            [{"image_prompt": "Historical illustration"}], ask, folder)
            self.assertEqual(calls[0], 1)
            self.assertEqual(a, b)

    def test_invalid_edit_missing_scene_defaults(self):
        self.assertEqual(len(e.normalize_edit({"edits": []}, 6)), 6)


if __name__ == "__main__":
    unittest.main()
