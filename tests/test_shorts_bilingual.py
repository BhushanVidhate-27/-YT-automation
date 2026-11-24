import unittest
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
