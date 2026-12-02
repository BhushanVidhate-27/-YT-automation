"""Offline cartoon editorial gates: no network, no publishing."""
import unittest
import os
from unittest.mock import patch
import cartoon_fiction as f

NARR_EN="The grumpy pizza suddenly starts running as everybody screams and chases it wildly"
NARR_HI="शरारती पिज़्ज़ा भाग जाता है और सब घबराकर उसके पीछे दौड़ पड़ते हैं"
VISUAL="A colorful animated cartoon blob chases a laughing pizza through a bouncy kitchen"
ACTION="The pizza sprints left while the blob slips and lands face-first in frosting"
def fake_response():
    return {"title_en":"The Pizza Fights Back",
            "title_hi":"पिज़्ज़ा ने सबको दौड़ाया",
            "visual_bible":"Original 2D colorful animated cartoon, consistent goofy purple bean protagonist, vivid background and exaggerated expression",
            "beats":[{"en":NARR_EN,"hi":NARR_HI,"visual":VISUAL,"action":ACTION} for i in range(8)]}

class FictionTests(unittest.TestCase):
    def setUp(self):
        env=patch.dict(os.environ,{"PDF_TOPIC_MODE":"false","IMAGE_FIRST_MODE":"false"})
        env.start()
        self.addCleanup(env.stop)

    def test_v1_v2_have_distinct_reservable_story_ids(self):
        v1=list(f.premises("v1"));v2=list(f.premises("v2"))
        self.assertGreaterEqual(len(v1),50)
        self.assertTrue(set(x["id"] for x in v1).isdisjoint(x["id"] for x in v2))
        self.assertTrue(set(x["topic"] for x in v1).isdisjoint(x["topic"] for x in v2))
    def test_fiction_requires_no_pretend_fact_sources(self):
        with patch.object(f,"ask",return_value=fake_response()):
            brief,scripts,evidence=f.plan("v2",set(),set())
        self.assertEqual(brief["source_urls"],[])
        self.assertEqual(brief["genre"],"fictional-cartoon")
        self.assertTrue(evidence["review"]["fiction"])
        self.assertIn("CARTOON",scripts["en"]["beats"][0]["image_prompt"])
        self.assertEqual(len(scripts["hi"]["beats"]),8)
    def test_v1_history_lock_and_skip(self):
        with patch.object(f,"ask",return_value=fake_response()):
            brief,scripts,_=f.plan("v1",set(),set())
            f.validate_lock(brief,scripts)
            next_brief,_,_=f.plan("v1",{brief["catalog_id"]},{f.normalized(brief["topic"])})
        self.assertNotEqual(brief["catalog_id"],next_brief["catalog_id"])
    def test_pdf_topic_selection_falls_back_to_unused_partition(self):
        os.environ["PDF_TOPIC_MODE"]="true"
        exhausted=list(f.premises("v1"))
        reserved={source["id"] for source in exhausted}
        topics={f.normalized(source["topic"]) for source in exhausted}
        with patch.object(f,"ask",return_value=fake_response()), \
             patch("gemini_fallback.generate_json",return_value={"pass":True}):
            brief,_,_=f.plan("v1",reserved,topics)
        self.assertIn(brief["catalog_id"],{source["id"] for source in f.premises("v2")})
    def test_fiction_reservations_fail_closed_on_mutation(self):
        with patch.object(f,"ask",return_value=fake_response()):
            brief,scripts,_=f.plan("v1",set(),set())
        changed={**brief,"topic":"Fake documentary about scientific breakthroughs"}
        with self.assertRaises(ValueError):
            f.validate_lock(changed,scripts)
    def test_cannot_generate_science_script_without_cartoon_direction(self):
        raw=fake_response()
        raw["visual_bible"]="Scientific documentary about planetary systems"
        source=next(f.premises("v2"))
        with self.assertRaisesRegex(ValueError,"consistency"):
            f.validate_plan(raw,source)

if __name__=="__main__":unittest.main()
