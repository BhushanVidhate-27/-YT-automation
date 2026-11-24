import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import discover_documentary as discovery
import drive_handoff as drive
import youtube_uploader as uploader


class OrchestrationTests(unittest.TestCase):
    def test_select_source_skips_previous_videos(self):
        yt = Mock()
        yt.search.return_value.list.return_value.execute.return_value = {
            "items": [
                {"id":{"videoId":"aaaaaaaaaaa"},"snippet":{"title":"Already used"}},
                {"id":{"videoId":"bbbbbbbbbbb"},"snippet":{"title":"Unused historical topic"}},
            ]
        }
        result = discovery.select_source(yt, ["history"], {"aaaaaaaaaaa"})
        self.assertEqual(result["video_id"],"bbbbbbbbbbb")

    def test_discovery_checks_view_counts_and_cutoff(self):
        yt = Mock()
        yt.search.return_value.list.return_value.execute.return_value = {
            "items": [{"id":{"videoId":video}, "snippet":{"title":"Historical topic"}}
                      for video in ("aaaaaaaaaaa", "bbbbbbbbbbb", "ccccccccccc")]
        }
        yt.videos.return_value.list.return_value.execute.return_value = {
            "items": [{"id":video, "statistics":{"viewCount":str(views)}}
                      for video, views in [("aaaaaaaaaaa", 900_000),
                                           ("bbbbbbbbbbb", 2_000_000),
                                           ("ccccccccccc", 3_000_000)]]
        }
        source = discovery.select_source(yt, ["history"], {"ccccccccccc"},
                                         min_views=1_000_000, published_before="2020-01-01T00:00:00Z")
        self.assertEqual(source["video_id"], "bbbbbbbbbbb")
        self.assertEqual(source["views"], 2_000_000)
        kwargs = yt.search.return_value.list.call_args.kwargs
        self.assertEqual(kwargs["publishedBefore"], "2020-01-01T00:00:00Z")

    def test_research_rejects_missing_topic(self):
        with self.assertRaises(ValueError):
            discovery.plan_original_topic(
                {"title":"History"},
                ask=lambda prompt: {"topic":""}
            )

    def test_drive_queries_escape_quotes(self):
        self.assertEqual(drive.escape_query("a'b"),"a\\'b")

    def test_uploader_dry_run_never_calls_youtube(self):
        service=Mock()
        manifest={"production_id":"gha_1_1","status":"READY","files":[
            {"name":"documentary_en.mp4","drive_id":"1","size":200},
            {"name":"documentary_hi.mp4","drive_id":"2","size":200},
            {"name":"render_report.json","drive_id":"3","size":200}
        ]}
        result=uploader.process(service,None,{"id":"f"},{"id":"m"},manifest,live=False)
        self.assertEqual(result["would_upload"],["en","hi"])
        service.assert_not_called()

    def test_missing_video_rejected_even_in_dry_run(self):
        with self.assertRaises(ValueError):
            uploader.process(Mock(),None,{},{"id":"x"},
                {"production_id":"123","files":[
                    {"name":"documentary_en.mp4"},
                    {"name":"render_report.json"}
                ]},live=False)


if __name__ == "__main__":
    unittest.main()
