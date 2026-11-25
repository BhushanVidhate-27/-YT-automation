import json
import unittest
from explainer_editorial import select_title,sentence_beats,TITLE_BANK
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
