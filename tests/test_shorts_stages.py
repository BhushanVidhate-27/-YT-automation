import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import shorts_stages as stages
import shorts_text as text

class ShortsStageTests(unittest.TestCase):
    def test_primary_timeout_and_json(self):
        response=Mock()
        response.json.return_value={"choices":[{"message":{"content":'{"topic":"test"}'},"finish_reason":"stop"}]}
        with patch.dict(os.environ,{"MODEL_BASE_URL":"https://example.invalid/v1","MODEL_API_KEY":"fake","MODEL_NAME":"test"}), patch("requests.post",return_value=response) as post:
            self.assertEqual(text.primary("prompt"),{"topic":"test"})
            self.assertEqual(post.call_args.kwargs["timeout"],(10,65))

    def test_primary_retries_then_fallback(self):
        with patch.object(text,"primary",side_effect=RuntimeError("primary failed")), patch.object(text,"fallback",return_value={"topic":"fallback"}) as fallback:
            self.assertEqual(text.generate_json("prompt"),{"topic":"fallback"})
            fallback.assert_called_once_with("prompt")

    def test_checkpoint_skips_only_unchanged_outputs(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(stages,"OUT",Path(folder)), patch.dict(os.environ,{"GITHUB_RUN_ID":"123"}):
            dest=Path(folder)/"reference_metadata.json"
            write=Mock(side_effect=lambda:dest.write_text("{}"))
            stages.checkpoint("discovery",write)
            stages.checkpoint("discovery",write)
            self.assertEqual(write.call_count,1)
            dest.write_text("corrupted")
            stages.checkpoint("discovery",write)
            self.assertEqual(write.call_count,2)
            state=json.loads((Path(folder)/"stage_checkpoints.json").read_text())
            self.assertEqual(state["discovery"]["status"],"complete")

    def test_failed_stage_not_marked_complete(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(stages,"OUT",Path(folder)), patch.dict(os.environ,{"GITHUB_RUN_ID":"123"}):
            with self.assertRaises(RuntimeError):
                stages.checkpoint("discovery",Mock(side_effect=RuntimeError("failure")))
            state=json.loads((Path(folder)/"stage_checkpoints.json").read_text())
            self.assertEqual(state["discovery"]["status"],"failed")

    def test_topic_normalization(self):
        self.assertEqual(stages.normalized("  Water: FLOW! "), "water flow")

    def test_resume_shares_original_identity_and_rejects_non_ids(self):
        with patch.dict(os.environ,{"GITHUB_RUN_ID":"123","SHORTS_RESUME_RUN_ID":"456"}):
            self.assertEqual(stages.identity(),"456")
        with patch.dict(os.environ,{"GITHUB_RUN_ID":"123","SHORTS_RESUME_RUN_ID":"../456"}):
            with self.assertRaisesRegex(ValueError,"Invalid run ID"):
                stages.identity()

    @patch("shorts_upload.resume")
    def test_public_stage_requires_opt_in_and_uses_current_run(self, resume):
        with patch.dict(os.environ,{"GITHUB_RUN_ID":"123","SHORTS_PUBLIC_UPLOAD":"false"},clear=True):
            with self.assertRaisesRegex(RuntimeError,"Public posting is disabled"):
                stages.publish_current_run()
        resume.assert_not_called()
        with patch.dict(os.environ,{"GITHUB_RUN_ID":"123","SHORTS_PUBLIC_UPLOAD":"true"},clear=True):
            stages.publish_current_run()
        resume.assert_called_once_with("123")

    def test_history_reads_other_plans_only(self):
        folders=[{"name":"bilingual_short_123","id":"self","mimeType":"application/vnd.google-apps.folder"},{"name":"bilingual_short_456","id":"other","mimeType":"application/vnd.google-apps.folder"}]
        def listing(service,parent,name=None):
            return folders if parent=="root" else [{"id":"plan"}]
        with patch("drive_handoff.list_children",side_effect=listing), patch("drive_handoff.download_json",return_value={"evidence":[{"id":"abc"}],"brief":{"topic":"Water flow!"}}) as download:
            self.assertEqual(stages.history(None,"root","123"),({"abc"},{"water flow"}))
            download.assert_called_once_with(None,"plan")

if __name__=="__main__":
    unittest.main()
