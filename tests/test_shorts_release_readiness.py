"""Regression checks for the live two-language Shorts entry point."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import manual_pipeline
import packaging_delivery
import production_policy
from youtube_packaging import editorial_thumbnail

ROOT = Path(__file__).resolve().parents[1]


class ShortsReleaseReadiness(unittest.TestCase):
    def test_both_languages_bootstrap_before_using_python(self):
        combined = (ROOT / ".github/workflows/shorts-both-channels.yml").read_text()
        for code in ("es", "hs"):
            self.assertIn(f"uses: ./.github/workflows/{code}.yml", combined)
            workflow = (ROOT / f".github/workflows/{code}.yml").read_text()
            self.assertNotIn("ghcr.io", workflow)
            self.assertNotIn("ref: main", workflow)
            self.assertLess(workflow.index("Install Shorts media runtime"), workflow.index("Verify expected YouTube channel"))
            discovery = workflow.index(f"manual_pipeline.py discover {code}")
            review = workflow.index(f"manual_pipeline.py review {code}")
            delivery = workflow.index(f"manual_pipeline.py deliver {code}")
            self.assertLess(discovery, review)
            self.assertLess(review, delivery)
            self.assertIn("inputs.full_pipeline && inputs.publish_public && !inputs.legacy_test", workflow)

    def test_editorial_and_delivery_helpers_are_callable(self):
        for fn in (editorial_thumbnail, packaging_delivery.archive_and_load, production_policy.execute):
            self.assertTrue(callable(fn))

    def test_delivery_rejects_changed_video_before_contacting_provider(self):
        with TemporaryDirectory() as folder:
            out = Path(folder)
            (out / "short_en.mp4").write_bytes(b"unreviewed")
            manual_pipeline.write(out / "manual_release_review.json", {
                "passed": True, "code": "es", "run_id": "12", "video_sha256": "not-the-reviewed-video",
            })
            with patch.object(manual_pipeline, "settings", return_value=("en", True, out)), patch.dict(os.environ, {"GITHUB_RUN_ID": "12"}):
                with self.assertRaisesRegex(RuntimeError, "Reviewed output changed"):
                    manual_pipeline.deliver("es")


if __name__ == "__main__":
    unittest.main()
