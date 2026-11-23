import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

import documentary_enhancements as e


class EnhancementTests(unittest.TestCase):
    def test_quota_429_fallback(self):
        self.assertTrue(e.is_quota_response(Mock(status_code=429)))

    def test_quota_403_text_fallback(self):
        r = Mock(status_code=403)
        r.json.return_value = {"errors": [{"message": "Daily Neurons quota exceeded"}]}
        self.assertTrue(e.is_quota_response(r))

    def test_bad_auth_not_confused_with_quota(self):
        r = Mock(status_code=401)
        self.assertFalse(e.is_quota_response(r))

    def test_audio_lengths_sum_to_duration(self):
        lengths = e.allocate_durations(["Short scene", "This is a longer scene"], 48)
        self.assertAlmostEqual(sum(lengths), 48)
        self.assertGreater(lengths[1], lengths[0])

    def test_fallback_card_is_valid_jpeg(self):
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "scene.jpg"
            result = e.local_fallback_card(
                "History of trade routes",
                "Traders travel across the ancient world to exchange goods.",
                3, dest,
            )
            self.assertTrue(result.exists())
            from PIL import Image
            with Image.open(result) as image:
                self.assertEqual(image.size, (1280, 720))

    def test_character_profile_is_cached(self):
        with tempfile.TemporaryDirectory() as temp:
            count = [0]
            def ask(_):
                count[0] += 1
                return {
                    "name": "Guide",
                    "visual_description": "A thoughtful guide in a long indigo cloak with a narrow face.",
                    "style_rules": "Painted outlines",
                }
            first = e.master_profile("Trade", ask, temp)
            second = e.master_profile("Trade", ask, temp)
            self.assertEqual(count[0], 1)
            self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
