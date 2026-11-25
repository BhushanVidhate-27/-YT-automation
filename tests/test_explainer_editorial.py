import json
import unittest
from unittest.mock import patch
import os
from explainer_editorial import select_title,sentence_beats,TITLE_BANK,edit_decisions,sentence_timeline
from shorts_timing import plan

class ExplainerTests(unittest.TestCase):
    def test_bank(self):
        titles=json.loads(TITLE_BANK.read_text())
        self.assertGreaterEqual(len(titles),40)
        self.assertEqual(len(set(titles)),len(titles))
        self.assertEqual(select_title(titles,[titles[0]]),titles[1])
        self.assertIsNone(select_title(titles,titles))
    def test_sentence_beats(self):
        self.assertEqual(sentence_beats("People needed water. They dug wells. Why?"),["People needed water.","They dug wells.","Why?"])
    def test_clause_split(self):
        a=" ".join(["word"]*18)+", "+" ".join(["more"]*18)+"."
        self.assertEqual(len(sentence_beats(a)),2)
    def test_short_adjustment(self):
        p=plan([3.0]*6)
        self.assertGreaterEqual(sum(f for f,_ in p),24*24)
        self.assertTrue(all(12<=f<=120 and .8<=t<=1.25 for f,t in p))
    def test_timing_gate(self):
        with self.assertRaises(ValueError):plan([.5]*6)
        with self.assertRaises(ValueError):plan([8.0]*6)
    def test_long_adjustment(self):
        p=plan([5.0]*12)
        self.assertLessEqual(sum(f for f,_ in p),59*24)
        self.assertTrue(all(.8<=t<=1.25 for _,t in p))

    def test_sentence_cuts_match_measured_boundaries(self):
        images=["a.jpg","b.jpg","c.jpg"]
        times=[2.02,12.31,3.04]
        edits=edit_decisions(["One.","Two.","Three."])
        art,lengths,shots=sentence_timeline(images,times,edits,24)
        self.assertEqual(art,images)
        self.assertEqual(len(shots),3)
        self.assertTrue(all(s["camera"]=="hold" for s in shots))
        self.assertEqual([s["source_scene"] for s in shots],[0,1,2])
        self.assertAlmostEqual(sum(lengths),round(sum(times)*24)/24)
        for i,shot in enumerate(shots):
            self.assertAlmostEqual(shot["end_seconds"],round(sum(times[:i+1])*24)/24)

    def test_explainer_mode_does_not_insert_camera_cuts(self):
        import shot_density
        import production_standards as standards
        with patch.dict(os.environ,{"EXPLAINER_MODE":"true"}):
            art,lengths,shots=shot_density.expand_shots(["a","b"],[13.2,3.4],edit_decisions(["One.","Two."]))
            self.assertEqual(len(art),2)
            self.assertEqual(standards.validate_timeline(lengths,shots)["shots"],2)
            self.assertEqual(standards.active_style_block(),standards.EXPLAINER_STYLE_BLOCK)
        with patch.dict(os.environ,{"EXPLAINER_MODE":"false","ENTERTAINMENT_MODE":"false"}):
            self.assertEqual(standards.active_style_block(),standards.STYLE_BLOCK)
