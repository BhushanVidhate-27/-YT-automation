"""Offline regression tests for the scoped publication workflow."""
import unittest
from pathlib import Path
from unittest.mock import patch
import publish_selected_test as publish

class SelectedPublicationTests(unittest.TestCase):
    def test_prebuilt_runtime(self):
        workflow=Path(".github/workflows/publish-selected-nov24.yml").read_text()
        self.assertIn("ghcr.io/bhushanvidhate-27/yt-automation-runtime:py311-v1",workflow)
        self.assertIn("packages: read",workflow)
        self.assertIn("ffmpeg -version",workflow)
        self.assertIn("ffprobe -version",workflow)
        self.assertIn("steps.runtime.outcome == 'success'",workflow)
        self.assertNotIn("schedule:",workflow)
        self.assertIn("ops/publish-selected-nov24.txt",workflow)
    def test_selected_ids_fixed(self):
        self.assertEqual(publish.LONG_VIDEO,"jQzJzqXWsjI")
        self.assertEqual(publish.SHORT_RUN,"45413752939")
    def test_missing_or_multiple_assets_fail_closed(self):
        for rows in ([],[1,2]):
            with self.assertRaises(RuntimeError):publish.one(rows,"asset")
