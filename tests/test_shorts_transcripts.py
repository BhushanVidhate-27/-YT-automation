import unittest
from unittest.mock import patch
from shorts_transcripts import parse_json3,fetch
class TranscriptTests(unittest.TestCase):
    def test_timestamp(self):
        self.assertEqual(parse_json3({"events":[{"tStartMs":500,"dDurationMs":1500,"segs":[{"utf8":"hello"}]}]}),[{"text":"hello","start":.5,"duration":1.5}])
    def test_fallback(self):
        class API:
            def fetch(self,*args,**kwargs): raise RuntimeError("blocked")
        with patch("shorts_transcripts.subtitles",return_value=[{"text":"hello","start":0,"duration":1}]):
            rows,provider,errors=fetch("abcdefghijk",API())
        self.assertEqual(provider,"yt-dlp")
        self.assertEqual(len(errors),1)
        self.assertTrue(rows)
