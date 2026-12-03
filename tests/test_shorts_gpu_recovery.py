"""Offline coverage for durable Shorts GPU request routing."""
import tempfile
import unittest
from unittest.mock import patch
import os
import kaggle_image as kg
import reference_video as rv

class ShortsGPURecoveryTests(unittest.TestCase):
    def test_pending_request_reuses_fixed_scope_and_never_recharges_cloudflare(self):
        refs=[("image/png",b"immutable reference bytes")]
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ,{
            "SHORTS_GPU_RECOVERY_DIR":directory,"REFERENCE_IMAGE_PROVIDER":"cloudflare",
            "MANUAL_FULL_PIPELINE":"true","KAGGLE_IMAGE_BACKUP":"true","LEGACY_TEST":"false"}):
            with patch.object(kg,"ensure_smoke"),patch.object(kg,"batch",side_effect=kg.RetryLater("queued")) as batch:
                with self.assertRaises(kg.RetryLater):
                    kg.reference_image("original prompt",refs,"portrait")
                self.assertEqual(batch.call_args.args[3],"short-reference-v1-image-env-v2")
            self.assertTrue(kg.reference_pending("original prompt",refs,"portrait"))
            self.assertFalse(kg.reference_pending("different prompt",refs,"portrait"))
            with patch.object(rv,"assert_image_authorized"),patch.object(rv,"cloudflare_reference_image") as cf,patch.object(kg,"ensure_smoke"),patch.object(kg,"batch",return_value=({"reference":b"approved candidate"},[])) as batch:
                self.assertEqual(rv.create_image("original prompt",refs,orientation="portrait"),b"approved candidate")
                cf.assert_not_called()
                self.assertEqual(batch.call_args.args[3],"short-reference-v1-image-env-v2")
