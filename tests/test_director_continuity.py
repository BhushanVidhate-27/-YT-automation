"""Regression tests for real storyboard context, source quality and preview safety."""
import json
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock

import documentary_enhancements as storyboard
import documentary_v2 as documentary
from PIL import Image
import script_narration as story
import video_editor_agent as editor
import production_standards as standards


class StoryAndEditorQualityTests(unittest.TestCase):
    def test_five_act_prompt_references_all_earlier_sections(self):
        past=[
            "The builders first measured stone ridges. PHASE_ONE_MARKER.",
            "They then discovered the flowing channel. PHASE_TWO_MARKER.",
            "A later wall began cracking from pressure. PHASE_THREE_MARKER.",
        ]
        prompt=story.draft_section_prompt(
            "Roman concrete",4,past[-1],{"original_angle":"chemical clues"},
            prior_sections=past)
        self.assertIn("PHASE_ONE_MARKER",prompt)
        self.assertIn("PHASE_TWO_MARKER",prompt)
        self.assertIn("PHASE_THREE_MARKER",prompt)
        self.assertIn("chemical clues",prompt)
        self.assertIn('"current_act": 4',prompt)
        self.assertIn("causal",prompt.lower())
        self.assertIn("do not",prompt.lower())

    def test_long_history_is_bounded_but_retains_early_and_late_detail(self):
        transcript="FIRST_DETAILS "+"and stone "*600+"FINAL_DETAILS"
        record=story.continuity_context([transcript])
        text=record[0]["already_narrated"]
        self.assertIn("FIRST_DETAILS",text)
        self.assertIn("FINAL_DETAILS",text)
        self.assertLess(len(text),2200)

    def test_storyboard_prompt_uses_adjacent_voice_and_actual_action(self):
        inputs=["Workers examine lime grains.", "Water travels through a narrow crack."]
        seen=[]
        def ask(prompt):
            seen.append(prompt)
            return {"scenes":[{"index":i,"subject":"lime particles",
                 "single_action":"Water enters a cracked lime-rich block",
                 "prompt":"Foreground fractured Roman mortar, visible seepage, dark backdrop",
                 "shot_size":"detail","lighting":"angled early morning",
                 "visual_kind":"detail"} for i in range(2)]}
        bible={"visual_description":"fictional painted guide with blue clothing and short hair"}
        with tempfile.TemporaryDirectory() as td:
            first=storyboard.plan_visuals("Roman mortar",inputs,bible,ask,td)
            self.assertEqual(len(first),2)
            self.assertIn("narrow crack",seen[0])
            self.assertIn("previous_narration",seen[0])
            self.assertIn("single_action",seen[0])
            # Same count, different script: must NOT reuse the old visual plan.
            changed=["Builders test a new wall.",inputs[1]]
            storyboard.plan_visuals("Roman mortar",changed,bible,ask,td)
        self.assertEqual(len(seen),2)

    def test_editor_uses_real_subject_action_not_truncated_style(self):
        heard=[]
        beats=[{
            "subject":"Calcium carbonate crystal in Roman mortar",
            "single_action":"Water crosses the fissure and deposits a white mineral",
            "shot_size":"extreme detail",
            "visual_kind":"detail",
            "image_prompt":standards.STYLE_BLOCK+
                " SUBJECT: calcium deposit. ONE ACTION: clear water fills the gap.",
        }]
        def ask(prompt):
            heard.append(prompt)
            return {"edits":[{"index":0,"shot_type":"detail",
                "camera":"push_in","transition":"cut",
                "overlay_type":"none","overlay_text":""}]}
        with tempfile.TemporaryDirectory() as td:
            result=editor.plan_edit("Roman mortar",["Rain entered a tiny crack."],beats,ask,td)
            self.assertEqual(result[0]["camera"],"push_in")
            self.assertIn("Calcium carbonate crystal",heard[0])
            self.assertIn("Water crosses the fissure",heard[0])
            self.assertIn("clear water fills the gap",heard[0])
            self.assertIn("Rain entered a tiny crack",heard[0])
            # Cache should prevent duplicate calls for unchanged inputs.
            editor.plan_edit("Roman mortar",["Rain entered a tiny crack."],beats,ask,td)
            self.assertEqual(len(heard),1)
            revised=[{**beats[0],"single_action":"A worker chisels the mortar surface"}]
            editor.plan_edit("Roman mortar",["Rain entered a tiny crack."],revised,ask,td)
            self.assertEqual(len(heard),2)
            self.assertIn("A worker chisels",heard[-1])

    def test_editor_rejects_missing_index_instead_of_generic_zoom(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaisesRegex(ValueError,"omitted scene decisions"):
                editor.plan_edit("Roman mortar",["Crack A","Crack B"],
                    [{},{"subject":"limestone"}],
                    lambda _:{"edits":[{"index":0,"camera":"push_in"}]},td)

    def test_ai_image_cache_needs_matching_provenance_not_just_existing_jpeg(self):
        with tempfile.TemporaryDirectory() as td:
            buffer=io.BytesIO()
            im=Image.new("RGB",(640,640),(40,80,110))
            im.paste((210,180,90),(0,0,320,320))
            im.save(buffer,format="JPEG")
            response=Mock()
            response.headers={"content-type":"image/jpeg"}
            response.content=buffer.getvalue()
            response.status_code=200
            with patch.object(documentary,"WORK",Path(td)), \
                 patch.dict(os.environ,{
                    "CLOUDFLARE_ACCOUNT_ID":"mock","CLOUDFLARE_API_TOKEN":"mock",
                    "IMAGE_PROVIDER":"cloudflare"}), \
                 patch.object(documentary.requests,"post",return_value=response) as api:
                image=documentary.image("Roman mortar bricks",0)
                documentary.image("Roman mortar bricks",0)
                self.assertEqual(api.call_count,1)
                self.assertTrue(image.with_suffix(".source.json").exists())
                documentary.image("Different historical subject",0)
                self.assertEqual(api.call_count,2)
                image.with_suffix(".source.json").unlink()
                documentary.image("Different historical subject",0)
                self.assertEqual(api.call_count,3)

    def test_quality_gate_does_not_confuse_more_cuts_with_more_art(self):
        report=standards.visual_source_quality(30,5,4,21)
        self.assertFalse(report["passes_source_mix_gate"])
        self.assertEqual(report["procedural_backup_cards"],21)
        self.assertTrue(report["does_not_certify_visual_quality"])
        good=standards.visual_source_quality(30,15,8,7)
        self.assertTrue(good["passes_source_mix_gate"])
        with self.assertRaises(ValueError):
            standards.visual_source_quality(30,10,10,15)


if __name__=="__main__":
    unittest.main()
