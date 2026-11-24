"""Offline regression tests for upstream-inspired original direction layer."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import production_standards as standards
import entertainment_direction as direction
from animated_environment import scene_kind
from speech_actor import action_for_shot


class EntertainmentDirectionTests(unittest.TestCase):
    def test_auto_style_and_explicit_style(self):
        self.assertEqual(direction.choose_style("auto","survival", "A cave"),"survival-noir")
        self.assertEqual(direction.choose_style("auto","comedy","internet mystery"),"meme-adventure")
        self.assertEqual(direction.choose_style("auto","mystery","Lost document"),"minimal-ink")
        self.assertEqual(direction.choose_style("minimal-ink","survival","Escape"),"minimal-ink")
        with self.assertRaises(ValueError):
            direction.choose_style("unlicensed-style")

    def test_separate_style_locks(self):
        with patch.dict(os.environ,{"ENTERTAINMENT_MODE":"false"}):
            self.assertEqual(standards.active_style_block(),standards.STYLE_BLOCK)
        with patch.dict(os.environ,{"ENTERTAINMENT_MODE":"true"}):
            self.assertEqual(standards.active_style_block(),
                             standards.ENTERTAINMENT_STYLE_BLOCK)

    def test_director_produces_story_specific_action_and_props(self):
        calls=[]
        def fake_ask(prompt):
            calls.append(prompt)
            batch=json.loads(prompt.split(" INPUT: ",1)[1])
            return {"scenes":[{
                "index":row["index"],
                "subject":"Ancient iron gate",
                "single_action":"The old gate swings open to reveal a hazard",
                "prop":"hinged iron gate",
                "environment":"stone corridor",
                "prompt":"A stone hallway with a gate on a separate movable layer",
                "shot_size":"close",
                "character_action":"surprised",
                "world_motion":"embers",
                "sfx_cue":"reveal",
                "caption_emphasis":"THE GATE MOVED"
            } for row in batch]}
        with tempfile.TemporaryDirectory() as td, patch.dict(
                os.environ,{"ENTERTAINMENT_MODE":"true"}):
            scenes=["I opened the gate and saw something impossible."]*6
            plan=direction.plan_visuals("The strange castle",scenes,fake_ask,td,
                                         style="survival-noir")
            self.assertEqual(len(plan),6)
            self.assertEqual(len(calls),2)
            self.assertTrue(all(p["character_action"]=="surprised" for p in plan))
            self.assertTrue(all(p["world_motion"]=="embers" for p in plan))
            self.assertTrue(all(standards.ENTERTAINMENT_STYLE_BLOCK in
                                p["image_prompt"] for p in plan))
            self.assertTrue(all("No stick figures" in p["image_prompt"] for p in plan))
            self.assertTrue(all(len(p["image_prompt"])<=1900 for p in plan))
            edits=direction.plan_edit(plan,td)
            self.assertEqual(len(edits),6)
            self.assertEqual(edits[0]["sfx_cue"],"reveal")
            self.assertEqual(action_for_shot(edits[0]),"surprised")
            self.assertEqual(scene_kind(edits[0]),"embers")
            self.assertEqual(json.loads((Path(td)/"entertainment_style.json").read_text())["style"],
                             "survival-noir")
            same=direction.plan_visuals("The strange castle",scenes,fake_ask,td,
                                         style="survival-noir")
            self.assertEqual(len(calls),2)
            self.assertEqual(same,plan)

    def test_invalid_model_values_are_not_executed(self):
        def fake_ask(prompt):
            batch=json.loads(prompt.split(" INPUT: ",1)[1])
            return {"scenes":[{
                "index":batch[0]["index"],
                "subject":"The clue","single_action":"A paper falls onto the desk",
                "character_action":"run; rm -rf /","world_motion":"code_eval()",
                "sfx_cue":"shell","caption_emphasis":"an impossible word"}]}
        with tempfile.TemporaryDirectory() as td, patch.dict(
                os.environ,{"ENTERTAINMENT_MODE":"true"}):
            plan=direction.plan_visuals("A mystery",["I found a clue"],fake_ask,td)
        self.assertEqual(plan[0]["character_action"],"talk")
        self.assertEqual(plan[0]["world_motion"],"dust")
        self.assertEqual(plan[0]["sfx_cue"],"none")


if __name__=="__main__":
    unittest.main()
