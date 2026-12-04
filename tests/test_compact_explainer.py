import unittest
from compact_explainer import check_runtime, evidence_rows, make_prompt, validate

class CompactExplainerTests(unittest.TestCase):
    def setUp(self):
        self.evidence=evidence_rows('[{"id":"A","url":"https://example.edu/record","fact":"Source one."},{"id":"B","url":"https://example.org/record","fact":"Source two."}]')
        scene={"visual":"A clay pot rolls down the ramp","narration":" ".join(["narration"]*57),"evidence_ids":["A"]}
        self.reply={"opening":scene["narration"],"title_promise":"Why the pot rolls.",
                    "acts":[{"beat":a,"scenes":[dict(scene) for _ in range(3)]}
                            for a in ("cold_open","mechanism","payoff")]}

    def test_runtime(self):
        for seconds in (180,240,300):check_runtime(seconds)
        for seconds in (179,301):
            with self.assertRaises(ValueError):check_runtime(seconds)

    def test_scene_evidence_rejects_unknown_id(self):
        self.assertEqual(len(validate(self.reply,self.evidence)),9)
        self.reply["acts"][1]["scenes"][0]["evidence_ids"]=["missing"]
        with self.assertRaises(ValueError):validate(self.reply,self.evidence)

    def test_lane_must_be_selected(self):
        self.assertIn("entertainment-explainer",make_prompt("entertainment-explainer","Topic",self.evidence))
        with self.assertRaises(ValueError):make_prompt("ancient-history-explainer"," ",self.evidence)
