import unittest
from reference_narrative_profile import act_brief, get_profile, TOPIC

class ReferenceNarrativeTests(unittest.TestCase):
    def test_opt_in(self):
        self.assertIsNone(get_profile("standard"))
        self.assertEqual(get_profile("vekso-inspired"), "vekso-inspired")
        with self.assertRaises(ValueError):
            get_profile("invalid")

    def test_sources_and_distinct_acts(self):
        acts = [act_brief(i, TOPIC) for i in range(1, 6)]
        self.assertEqual(len({a["must_follow_this_act"] for a in acts}), 5)
        self.assertTrue(all(a["source_urls_for_reference"] for a in acts))
        self.assertFalse(act_brief(1, "Another subject")["source_urls_for_reference"])
        with self.assertRaises(ValueError):
            act_brief(6, TOPIC)
