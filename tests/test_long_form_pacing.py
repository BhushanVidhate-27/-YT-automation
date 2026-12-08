"""Long-form timeline regressions for measured English and Hindi tracks."""
import os
import unittest
from unittest.mock import patch

import production_standards as standards
import shot_density


class LongPacingTests(unittest.TestCase):
    def timeline(self, durations, mode="true"):
        images=[f"original_{i}.jpg" for i in range(len(durations))]
        edits=[{"camera":"hold","overlay_type":"date","overlay_text":"600 BCE"} for _ in images]
        with patch.dict(os.environ, {"EXPLAINER_MODE":mode,"MAX_SHOT_SECONDS":"12"}):
            return shot_density.long_timeline(images,durations,edits)

    def test_bilingual_frame_exact_caps_and_reuse(self):
        for language, durations in {
            "en":[13.18, 12.32]*7+[25.01],
            "hi":[23.21, 9.25]*4+[27.21, 17.21],
        }.items():
            for mode in ("true","false"):
                with self.subTest(language=language,explainer=mode):
                    images,lengths,shots=self.timeline(durations,mode)
                    self.assertAlmostEqual(sum(lengths),round(sum(durations)*24)/24)
                    self.assertLessEqual(lengths[0],3)
                    self.assertLessEqual(max(lengths),10)
                    self.assertLessEqual(max(t for t,s in zip(lengths,shots)
                                             if s["start_seconds"]<120),5)
                    self.assertEqual(len(set(images)),len(durations))
                    self.assertEqual([s["source_scene"] for s in shots if not s["beat"]],
                                     list(range(len(durations))))
                    for i,s in enumerate(shots[1:],1):
                        self.assertEqual(s["start_seconds"],shots[i-1]["end_seconds"])
                        if s["beat"]:
                            self.assertEqual(s["source_asset"],shots[i-1]["source_asset"])
                            self.assertNotEqual(s["camera"],shots[i-1]["camera"])
                            self.assertEqual(s["overlay_type"],"none")
                    self.assertTrue(any(s["camera"]=="detail" for s in shots))

    def test_near_three_second_hook_does_not_end_with_flash_frame(self):
        _,lengths,_=self.timeline([3.04,4.4])
        self.assertGreater(lengths[1],1.4)
        self.assertLessEqual(lengths[0],3)

    def test_validator_rejects_overlong_explainer_even_if_config_allows_12(self):
        _,t,shots=self.timeline([11,121])
        for i, seconds in ((0,3.2),(1,5.2),(len(t)-1,11)):
            with self.subTest(i=i):
                bad=t[:];bad[i]=seconds
                with patch.dict(os.environ, {"EXPLAINER_MODE":"true","MAX_SHOT_SECONDS":"12"}):
                    with self.assertRaisesRegex(ValueError,"Long-form shot"):
                        standards.validate_timeline(bad,shots)

    def test_existing_sentence_only_timeline_is_unchanged(self):
        with patch.dict(os.environ, {"EXPLAINER_MODE":"true"}):
            _,lengths,shots=shot_density.expand_shots(["still.jpg"],[11],[{}])
        self.assertEqual(lengths,[11])
        self.assertEqual(shots[0]["camera"],"hold")


if __name__=="__main__":
    unittest.main()
