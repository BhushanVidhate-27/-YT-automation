"""Mocked, offline audience-planning and story-framework tests."""
import json
import tempfile
import unittest
from pathlib import Path

import entertainment_audience as audience
import entertainment_script


def sample_response():
    return {
        **{key:[f"{key.replace('_',' ')} insight for audience situation number {i}"
                 for i in range(10)] for key in audience.BUCKETS},
        "hook":"A locked gate moves before the narrator touches it",
        "value":"Discover how an impossible-looking event changes the protagonist's plan",
        "resolution":"The gate mechanism is revealed as the earned story payoff",
        "cta":"Would you open the gate or run away?",
        "cta_goal":"comments",
    }


class AudiencePromptTests(unittest.TestCase):
    def test_eight_categories_have_ten_distinct_hypotheses(self):
        result=audience.normalize(sample_response())
        self.assertEqual(result["status"],"hypotheses_unverified")
        self.assertEqual(len(audience.BUCKETS),8)
        self.assertEqual(sum(len(result[key]) for key in audience.BUCKETS),80)

    def test_reject_invented_shortcut_and_duplicates(self):
        broken=sample_response()
        broken["common_problems"]=["Repetition"]*10
        with self.assertRaises(ValueError):
            audience.normalize(broken)
        broken=sample_response()
        broken["frustrations"]=["Only one"]
        with self.assertRaises(ValueError):
            audience.normalize(broken)

    def test_one_model_call_and_validated_disk_cache(self):
        calls=[]
        def ask(prompt):
            calls.append(prompt)
            return sample_response()
        with tempfile.TemporaryDirectory() as td:
            info={"original_angle":"A new adventure","genre":"mystery"}
            first=audience.build("The door",info,ask,td)
            again=audience.build("The door",info,ask,td)
            self.assertEqual(first,again)
            self.assertEqual(len(calls),1)
            self.assertIn("not demographic or historical facts",calls[0])
            self.assertTrue((Path(td)/"audience_strategy.json").exists())

    def test_malformed_model_output_does_not_invent_audience_data(self):
        with tempfile.TemporaryDirectory() as td:
            result=audience.build("The door",{},lambda _:{"common_problems":[]},td)
            self.assertIsNone(result)
            self.assertEqual(json.loads(
                (Path(td)/"audience_strategy.json").read_text())["status"],"unavailable")

    def test_act_context_rotates_and_cta_only_closes_story(self):
        profile=audience.normalize(sample_response())
        first=audience.for_act(profile,1)
        last=audience.for_act(profile,5)
        self.assertEqual(first["story_role"],"hook")
        self.assertEqual(last["story_role"],"payoff")
        self.assertNotEqual(first["viewer_insights"]["audience_phrases"],
                            last["viewer_insights"]["audience_phrases"])
        self.assertEqual(first["optional_cta"],"")
        self.assertEqual(last["cta_goal"],"comments")
        self.assertIn("would you",last["optional_cta"].lower())

    def test_story_prompt_distinguishes_hypotheses_from_evidence(self):
        profile=audience.normalize(sample_response())
        first=entertainment_script.prompt(
            "A mystery",1,[],{"audience_context":audience.for_act(profile,1)})
        ending=entertainment_script.prompt(
            "A mystery",5,["I failed"],{"audience_context":audience.for_act(profile,5)})
        self.assertIn("HOOK, VALUE, RESOLUTION, CTA",first)
        self.assertIn("HYPOTHESES",first)
        self.assertIn("cta_goal",ending)
        self.assertIn("Would you open the gate",ending)

    def test_no_cta_is_not_forced(self):
        response=sample_response()
        response["cta_goal"]="none"
        response["cta"]="Please subscribe now"
        profile=audience.normalize(response)
        self.assertEqual(profile["cta"],"")
        self.assertEqual(audience.for_act(profile,5)["optional_cta"],"")


if __name__=="__main__":
    unittest.main()
