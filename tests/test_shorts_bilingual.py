import unittest
from shorts_bilingual import validate_script

class ShortsTests(unittest.TestCase):
    def test_hindi_required(self):
        beat={"narration":"English only","image_prompt":"cup","action":"water flows"}
        with self.assertRaises(ValueError):
            validate_script({"beats":[beat]*6},"hi")

    def test_valid_hindi(self):
        beat={"narration":"पानी नीचे जाता है","image_prompt":"cup","action":"water flows"}
        self.assertEqual(len(validate_script({"beats":[beat]*6},"hi")),6)

    def test_no_missing_action(self):
        with self.assertRaises(ValueError):
            validate_script({"beats":[{"narration":"hello","image_prompt":"cup"}]*6},"en")
