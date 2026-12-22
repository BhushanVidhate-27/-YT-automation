from pathlib import Path
import unittest

import yaml


class GenerationProfilesTest(unittest.TestCase):
    def test_editorial_and_voice_configuration_never_leak_into_tests_or_publishing(self):
        root=Path(__file__).resolve().parents[1]/".github/workflows"
        expected={"catalog","voice-hi","voice-en"}
        for lang in ("es","hs"):
            with self.subTest(lang=lang):
                flow=yaml.load((root/f"{lang}.yml").read_text(),Loader=yaml.BaseLoader)
                controls=flow["on"]["workflow_call"]["inputs"]
                self.assertEqual(controls["editorial_pick"]["default"],"")
                self.assertEqual(controls["english_voice_profile"]["default"],"")
                job=flow["jobs"]["generate"]
                self.assertNotIn("SHORTS_EDITORIAL_PICK",job["env"])
                self.assertNotIn("SHORTS_REQUIRE_GOOGLE_EN",job["env"])
                seen=set()
                for step in job["steps"]:
                    env=step.get("env",{})
                    if "SHORTS_REQUIRE_GOOGLE_EN" in env:
                        key=step["run"].strip().split()[-1]
                        seen.add(key)
                        self.assertIn(key,expected)
                        self.assertIn("charon-original",env["GOOGLE_TTS_MODEL"])
                        self.assertEqual(env["SHORTS_GOOGLE_VOICE_RECOVERY"],"true")
                    if "SHORTS_EDITORIAL_PICK" in env:
                        self.assertTrue(step["run"].strip().endswith("shorts_stages.py catalog"))
                self.assertEqual(seen,expected)


if __name__=="__main__":
    unittest.main()
