import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch

from PIL import Image
import youtube_packaging as packaging
import youtube_uploader as uploader


class PackagingTests(unittest.TestCase):
    def test_english_and_hindi_metadata_are_private(self):
        chapters=packaging.chapters_from_durations([14.0]*35)
        self.assertEqual(chapters[0]["seconds"],0)
        self.assertGreaterEqual(len(chapters),3)
        for a,b in zip(chapters,chapters[1:]):
            self.assertGreaterEqual(b["seconds"]-a["seconds"],10)
        for lang in ("en","hi"):
            item=packaging.safe_metadata("The history of Roman aqueducts",lang,chapters,
                 "YT-AUTO-EPISODE:PRODUCTION_ID:"+lang)
            self.assertEqual(item["privacyStatus"],"private")
            self.assertTrue(item["containsSyntheticMedia"])
            self.assertEqual(len(item["title_variants"]),3)
            self.assertTrue(all(len(x)<=100 for x in item["title_variants"]))
            self.assertLess(len(item["description"].encode("utf-8")),4500)
            self.assertLess(len(",".join(item["tags"])),500)
            self.assertIn("00:00 Introduction",item["description"])

    def test_media_credits_are_preserved_and_source_is_required(self):
        metadata=packaging.safe_metadata(
            "Roman aqueducts","en",
            packaging.chapters_from_durations([25.0]*8),
            "YT-AUTO-EPISODE:PRODUCTION_ID:en",
            [{"credit":"Museum curator","license":"CC BY 4.0",
              "source_url":"https://commons.wikimedia.org/wiki/File:Example"}])
        self.assertIn("Museum curator",metadata["description"])
        self.assertIn("CC BY 4.0",metadata["description"])

    def test_reject_short_chapter_source(self):
        with self.assertRaises(ValueError):
            packaging.chapters_from_durations([2.0,2.0,2.0])

    def test_production_marker_substitution(self):
        replaced=packaging.replace_marker(
            "YT-AUTO-EPISODE:PRODUCTION_ID:hi","gha_12_1","hi")
        self.assertEqual(replaced,"YT-AUTO-EPISODE:gha_12_1:hi")

    def test_pack_creates_three_1080p_mobile_safe_thumbnails_each_language(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            photo=root/"source.jpg"
            Image.new("RGB",(1280,720),(42,77,103)).save(photo,quality=85)
            result=packaging.create_pack("Roman aqueducts",
                                        [photo,photo,photo],
                                        [24.0]*15,[26.0]*15,root)
            for lang in ("en","hi"):
                self.assertEqual(len(result[lang]["thumbnail_variants"]),3)
                self.assertTrue((root/f"packaging_{lang}.json").exists())
                for i in (1,2,3):
                    file=root/f"thumbnail_{lang}_{i}.jpg"
                    with Image.open(file) as thumbnail:
                        self.assertEqual(thumbnail.size,(1920,1080))
                    self.assertLess(file.stat().st_size,2_000_000)
                    self.assertTrue((root/f"thumbnail_{lang}_{i}_mobile.jpg").exists())

    def test_private_insert_sets_synthetic_flags_and_silences_notifications(self):
        youtube=Mock()
        request=youtube.videos.return_value.insert.return_value
        request.next_chunk.return_value=(None,{"id":"video123"})
        with tempfile.TemporaryDirectory() as td:
            movie=Path(td)/"documentary_en.mp4"
            movie.write_bytes(b"movie"*300)
            video_id=uploader.upload_private(youtube,movie,
                 "Ancient Roman Aqueducts", "An illustrated historical overview.",
                 {"tags":["history"],"containsSyntheticMedia":True})
        self.assertEqual(video_id,"video123")
        args=youtube.videos.return_value.insert.call_args
        self.assertEqual(args.kwargs["body"]["status"]["privacyStatus"],"private")
        self.assertTrue(args.kwargs["body"]["status"]["containsSyntheticMedia"])
        self.assertFalse(args.kwargs["notifySubscribers"])

    def test_existing_uploaded_id_gets_thumbnail_without_video_reupload(self):
        youtube=Mock()
        youtube.videos.return_value.list.return_value.execute.return_value={
            "items":[{"id":"prev_en","status":{"privacyStatus":"private"}},
                     {"id":"prev_hi","status":{"privacyStatus":"private"}}]}
        manifest={"production_id":"gha_2_1","status":"PARTIAL",
                  "files":[{"name":"documentary_en.mp4","drive_id":"e","size":300},
                           {"name":"documentary_hi.mp4","drive_id":"h","size":300},
                           {"name":"render_report.json","drive_id":"r","size":500}],
                  "youtube":{"en":{"id":"prev_en","privacy":"private"},
                             "hi":{"id":"prev_hi","privacy":"private"}}}
        pack={"title":"History of Aqueducts",
              "title_variants":["History of Aqueducts","Aqueducts: Explained","Roman Waterways"],
              "description":"Original history overview",
              "language":"en","privacyStatus":"private"}
        with patch.object(uploader,"read_packaging",return_value=pack), \
             patch.object(uploader,"upload_thumbnail",return_value=True) as thumb, \
             patch.object(uploader,"update_manifest") as updated:
            result=uploader.process(Mock(),youtube,{"id":"folder"},
                {"id":"manifest"},manifest,live=True)
        self.assertEqual(result["youtube"]["en"]["id"],"prev_en")
        self.assertTrue(result["youtube"]["en"]["thumbnail_set"])
        self.assertEqual(thumb.call_count,2)
        youtube.videos.return_value.insert.assert_not_called()
        self.assertGreaterEqual(updated.call_count,3)

    def test_legacy_manifest_dryrun_still_supported(self):
        record={"production_id":"gha_old_1","files":[{"name":"documentary_en.mp4"},
                {"name":"documentary_hi.mp4"},{"name":"render_report.json"}]}
        result=uploader.process(Mock(),None,{},{"id":"m"},record,live=False)
        self.assertEqual(result["would_upload"],["en","hi"])


if __name__=="__main__":
    unittest.main()
