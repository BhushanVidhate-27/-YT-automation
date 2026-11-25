import copy
import unittest
from unittest.mock import patch

import shorts_catalog
from shorts_upload import upload


class ShortsCatalogTests(unittest.TestCase):
    def test_same_visual_beats_and_unpublished_selection(self):
        episodes = shorts_catalog.catalog()
        brief, pair = shorts_catalog.select({episodes[0]["id"]}, set())
        self.assertEqual(brief["catalog_id"], episodes[1]["id"])
        for en, hi in zip(pair["en"]["beats"], pair["hi"]["beats"], strict=True):
            self.assertEqual({k: v for k, v in en.items() if k != "narration"},
                             {k: v for k, v in hi.items() if k != "narration"})
        with self.assertRaisesRegex(RuntimeError, "No unused"):
            shorts_catalog.select({episode["id"] for episode in episodes}, set())

    def test_factual_drift_and_missing_sources_block(self):
        brief, pair = shorts_catalog.select(set(), set())
        self.assertEqual(shorts_catalog.validate_lock(brief, pair), pair)
        changed = copy.deepcopy(pair)
        changed["hi"]["beats"][0]["narration"] += " सौ गुना।"
        with self.assertRaisesRegex(ValueError, "differ"):
            shorts_catalog.validate_lock(brief, changed)
        with self.assertRaisesRegex(ValueError, "differ"):
            shorts_catalog.validate_lock({**brief, "source_urls":[]}, pair)

    @patch("youtube_uploader.youtube_client")
    def test_automatic_publishing_rejects_legacy_plan_before_youtube(self, client):
        with self.assertRaisesRegex(ValueError, "locked catalog"):
            upload(None, "manifest", {
                "kind":"shorts", "target_privacy":"public",
                "status":"READY", "production_id":"shorts-123",
            }, None, require_catalog=True)
        client.assert_not_called()
