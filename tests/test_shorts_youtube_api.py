import unittest
from unittest.mock import Mock
from shorts_youtube_api import discover,seconds
class YouTubeDiscoveryTests(unittest.TestCase):
    def test_duration(self):
        self.assertEqual(seconds("PT2M15S"),135)
        self.assertEqual(seconds("PT30S"),30)
        self.assertIsNone(seconds("bad"))
    def test_metadata_only(self):
        y=Mock()
        y.channels().list().execute.return_value={"items":[{"contentDetails":{"relatedPlaylists":{"uploads":"UU123"}}}]}
        y.playlistItems().list().execute.return_value={"items":[{"contentDetails":{"videoId":"abcdefghijk"}}]}
        y.videos().list().execute.return_value={"items":[{"id":"abcdefghijk","snippet":{"title":"A short"},"contentDetails":{"duration":"PT45S","caption":"true"},"statistics":{"viewCount":"100"}}]}
        rows=discover(y,{"url":"https://www.youtube.com/@example"})
        self.assertEqual(rows[0]["views"],100)
        self.assertEqual(rows[0]["seconds"],45)
        self.assertNotIn("transcript",rows[0])
        y.channels().list.assert_called_with(part="contentDetails",forHandle="@example")
    def test_missing_channel(self):
        y=Mock()
        y.channels().list().execute.return_value={"items":[]}
        with self.assertRaises(ValueError):
            discover(y,{"url":"https://www.youtube.com/@example"})
