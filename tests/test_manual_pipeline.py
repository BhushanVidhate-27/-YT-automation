"""Offline verification of manual production routing and publication guards."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import manual_pipeline as pipeline

class ManualPipelineTests(unittest.TestCase):
    def test_manual_workflow_no_automatic_trigger(self):
        wrapper=Path(".github/workflows/full-pipeline.yml").read_text()
        self.assertIn("workflow_dispatch:",wrapper)
        for trigger in ("  schedule:","  push:","  pull_request:"):
            self.assertNotIn(trigger,wrapper)
        for name in ("daily-documentary.yml","drive-to-youtube.yml","shorts-bilingual.yml"):
            old=Path(".github/workflows",name).read_text()
            self.assertNotIn("  schedule:",old)
            if name=="drive-to-youtube.yml":
                self.assertNotIn("  workflow_run:",old)
        for code in pipeline.CODES:
            self.assertIn("./.github/workflows/"+code+".yml",wrapper)
            y=Path(".github/workflows",code+".yml").read_text()
            self.assertLess(y.index("manual_pipeline.py discover "+code),y.index("manual_pipeline.py review "+code))
            self.assertLess(y.index("manual_pipeline.py review "+code),y.index("manual_pipeline.py deliver "+code))
            self.assertIn("inputs.full_pipeline && !inputs.verify_channel && !inputs.legacy_test",y)
            self.assertIn("inputs.full_pipeline && inputs.publish_public && !inputs.legacy_test",y)
            self.assertNotIn("  schedule:",y)
            if code.endswith("l"):
                self.assertIn("episode-script-v3-"+code+"-",y)
                self.assertIn("ENABLE_KAGGLE_MOTION: 'false'",y)

    def test_research_fetches_full_extracts_individually(self):
        calls=[]
        def wiki(params):
            calls.append(params)
            if params.get("list")=="search":
                return {"search":[{"pageid":1},{"pageid":2}]}
            self.assertNotIn("|",params["pageids"])
            n=params["pageids"]
            return {"pages":[{"title":"Page "+n,"fullurl":"https://en.wikipedia.org/wiki/Page_"+n,"extract":"Evidence "*80}]}
        notes=pipeline.collect_wiki_notes(wiki,["topic","subject"])
        self.assertEqual(len(notes),2)
        self.assertEqual(sum("pageids" in p for p in calls),2)

    def test_manual_wrappers_default_private_and_unscheduled(self):
        for code in pipeline.CODES:
            y=Path(".github/workflows/test-"+code+".yml").read_text()
            self.assertIn("workflow_dispatch:",y)
            self.assertNotIn("  schedule:",y)
            self.assertNotIn("  push:",y)
            self.assertIn("test_private: true",y)
            self.assertIn("default: false",y)
            self.assertIn("./.github/workflows/"+code+".yml",y)

    def test_curated_fallback_has_distinct_topics_and_sources(self):
        hi=pipeline.choose_research_pack("hi",set())
        en=pipeline.choose_research_pack("en",set())
        self.assertNotEqual(hi["topic"],en["topic"])
        for p in (hi,en):
            self.assertGreaterEqual(len({x["url"] for x in p["notes"]}),2)
        self.assertNotEqual(pipeline.choose_research_pack("hi",{hi["topic"]})["topic"],hi["topic"])

    def test_translation_recovers_missing_index_and_partial(self):
        import documentary_enhancements as enh
        with tempfile.TemporaryDirectory() as td, patch.dict(os.environ,{"MANUAL_FULL_PIPELINE":"false"}):
            calls=[]
            def ask(prompt):
                rows=json.loads(prompt.split("Source: ",1)[1])
                ids=[r["index"] for r in rows]
                calls.append(ids)
                return {"items":[{"index":i,"hindi":"पानी बहता है"} for i in (ids[:1] if len(ids)>1 else ids)]}
            result=enh.translate_scenes(["Water flows.","Stone channels.","A bridge."],ask,td)
            self.assertEqual(len(result),3)
            self.assertEqual(calls,[[0,1,2],[1],[2]])
            self.assertEqual(enh.translate_scenes(["Water flows.","Stone channels.","A bridge."],lambda _:self.fail("cache not reused"),td),result)

    def test_checkpoint_allowlist(self):
        import episode_checkpoint as ep
        for name in ("section_01.json","hindi_scenes.partial.json","visual_plan.partial.json","scenes/clip_hi_010.mp4.cache.json","scenes/audio_001.wav.cache.json"):
            self.assertTrue(ep.allowed(name),name)
        for name in ("../secret","manual_release_review.json","scenes/../../secret","documentary_hi.mp4"):
            self.assertFalse(ep.allowed(name),name)

    def test_kaggle_deferred_classifier(self):
        import kaggle_image as kg
        for text in ("HTTP 429","Cloudflare free image quota","HTTP 503","connection failed"):
            self.assertTrue(kg.transient(text),text)
        for text in ("HTTP 401","HTTP 400","wrong character pose"):
            self.assertFalse(kg.transient(text),text)

    def test_legacy_and_wrong_language_rejected(self):
        with patch.dict(os.environ, {"MANUAL_FULL_PIPELINE":"true","LEGACY_TEST":"true","MIGRATION_LANGUAGE":"hi"}):
            with self.assertRaises(RuntimeError):
                pipeline.settings("hs")
        with patch.dict(os.environ, {"MANUAL_FULL_PIPELINE":"true","LEGACY_TEST":"false","MIGRATION_LANGUAGE":"hi"}):
            with self.assertRaises(RuntimeError):
                pipeline.settings("es")

    def test_publish_requires_current_pass_and_exact_file_hash(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            with patch.object(pipeline,"settings",return_value=("hi",True,root)),patch.dict(os.environ,{"GITHUB_RUN_ID":"123"}):
                report=root/"manual_release_review.json"
                pipeline.write(report,{"passed":False,"code":"hs","run_id":"123"})
                with self.assertRaises(RuntimeError):
                    pipeline.deliver("hs")
                video=root/"short_hi.mp4"
                video.write_bytes(b"changed")
                pipeline.write(report,{"passed":True,"code":"hs","run_id":"123","video_sha256":"bad"})
                with self.assertRaises(RuntimeError):
                    pipeline.deliver("hs")

if __name__=="__main__":
    unittest.main()
