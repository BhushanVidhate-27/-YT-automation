import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
import shot_density as shots
import free_visual_providers as providers
import youtube_uploader as uploader
import drive_handoff as drive


class PipelineImprovementsTests(unittest.TestCase):
    def test_long_scene_uses_short_shots(self):
        pictures,durations,edits=shots.expand_shots(
            ["art.jpg"],[22.0],[{"camera":"hold","overlay_type":"chapter",
                                   "overlay_text":"ANCIENT HISTORY"}])
        self.assertGreaterEqual(len(pictures),4)
        self.assertAlmostEqual(sum(durations),22)
        self.assertTrue(all(x<=6 for x in durations))
        self.assertEqual(edits[1]["overlay_text"],"")

    def test_multiple_scenes_preserve_duration(self):
        _,durations,edits=shots.expand_shots(
            ["a","b"],[17.0,4.0],[{},{}])
        self.assertAlmostEqual(sum(durations),21.0)
        self.assertEqual(len(edits),4)

    def test_safe_query_discards_punctuation(self):
        self.assertEqual(providers.safe_query("Roman! Aqueducts @ 400 CE"),
                         "Roman Aqueducts 400 CE")

    def test_media_source_dedup_skips_repeated_url(self):
        existing={"https://example.org/previous"}
        with patch.object(providers,"commons_search",return_value=[
            {"provider":"wikimedia","source_url":"https://example.org/previous",
             "url":"https://upload.wikimedia.org/abc.jpg"},
            {"provider":"wikimedia","source_url":"https://example.org/new",
             "url":"https://upload.wikimedia.org/def.jpg"}]), \
             patch.object(providers,"fetch_image",return_value=Path("asset.jpg")) as fetched:
            image,credit=providers.source_image("Ancient Rome",0,Path("asset.jpg"),existing)
            self.assertEqual(credit["source_url"],"https://example.org/new")
            self.assertEqual(fetched.call_count,1)

    def test_no_download_from_untrusted_hostname(self):
        with self.assertRaises(ValueError):
            providers.fetch_image({"provider":"pexels",
                "url":"https://pexels.com.evil.example/img.jpg"},Path("bad.jpg"))

    def test_duplicate_drive_file_reused_if_size_matches(self):
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/"documentary.mp4"
            f.write_bytes(b"x"*60000)
            service=Mock()
            with patch.object(drive,"list_children",return_value=[
                {"id":"existing","name":f.name,"size":"60000"}]):
                out=drive.upload_file(service,"folder",f)
            self.assertEqual(out["drive_id"],"existing")
            service.files().create.assert_not_called()

    def test_tiny_valid_json_media_credits_is_accepted(self):
        with tempfile.TemporaryDirectory() as td:
            file=Path(td)/"media_credits.json"
            file.write_text("[]",encoding="utf-8")
            service=Mock()
            service.files().create().execute.return_value={
                "id":"credits","name":file.name,"size":"2"}
            with patch.object(drive,"list_children",return_value=[]):
                result=drive.upload_file(service,"folder",file)
            self.assertEqual(result["size"],2)

    def test_dry_run_does_not_upload_anything(self):
        service=Mock()
        manifest={"production_id":"gha_5_1","files":[
            {"name":"documentary_en.mp4"},{"name":"documentary_hi.mp4"},
            {"name":"render_report.json"}]}
        result=uploader.process(service,None,{},{"id":"1"},manifest,live=False)
        self.assertEqual(result["would_upload"],["en","hi"])


if __name__=="__main__":
    unittest.main()
