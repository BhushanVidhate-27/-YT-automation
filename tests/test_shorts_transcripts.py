import subprocess
import os
import unittest
from unittest.mock import patch, Mock
from shorts_transcripts import parse_json3, fetch, validate_rows, diagnose, hosted

class RequestBlocked(Exception):
    pass

class API:
    def fetch(self,*args,**kwargs): raise RequestBlocked()

VALID=[{"text":"hello","start":0,"duration":1}]

class TranscriptTests(unittest.TestCase):
    def setUp(self):
        env=patch.dict(os.environ,{'SUPADATA_API_KEY':''})
        env.start()
        self.addCleanup(env.stop)
    def test_timestamp(self):
        self.assertEqual(parse_json3({"events":[{"tStartMs":500,"dDurationMs":1500,"segs":[{"utf8":"hello"}]}]}),[{"text":"hello","start":.5,"duration":1.5}])
    def test_fallback(self):
        with patch("shorts_transcripts.subtitles",return_value=VALID):
            rows,provider,errors=fetch("abcdefghijk",API())
        self.assertEqual(provider,"yt-dlp")
        self.assertEqual(errors[0]["category"],"youtube_request_blocked")
        self.assertEqual(rows,VALID)
    def test_both_blocked_fail_closed(self):
        error=subprocess.CalledProcessError(1,["yt-dlp"],stderr=b"Sign in to confirm you're not a bot")
        with patch("shorts_transcripts.subtitles",side_effect=error):
            rows,provider,errors=fetch("abcdefghijk",API())
        self.assertEqual(rows,[])
        self.assertIsNone(provider)
        self.assertEqual([e["category"] for e in errors],["youtube_request_blocked","youtube_access_challenge"])
    def test_primary_success_no_fallback(self):
        class Good:
            def fetch(self,*args,**kwargs): return self
            def to_raw_data(self): return VALID
        with patch("shorts_transcripts.subtitles") as fallback:
            self.assertEqual(fetch("abcdefghijk",Good()),(VALID,"youtube-transcript-api",[]))
            fallback.assert_not_called()
    def test_invalid_timestamps(self):
        for value in (-1,float("nan"),float("inf")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_rows([{"text":"hello","start":value,"duration":1}])
    def test_empty(self):
        with self.assertRaises(ValueError): parse_json3({"events":[]})
    def test_timeout(self):
        self.assertEqual(diagnose(subprocess.TimeoutExpired("yt-dlp",90)),"provider_timeout")
    def test_no_sensitive_stderr(self):
        error=subprocess.CalledProcessError(1,["yt-dlp"],stderr=b"HTTP Error 403 private signed URL")
        self.assertEqual(diagnose(error),"http_403")
    def test_bad_primary_uses_fallback(self):
        class Bad:
            def fetch(self,*args,**kwargs): return self
            def to_raw_data(self): return [{"text":"bad","start":-5,"duration":1}]
        with patch("shorts_transcripts.subtitles",return_value=VALID):
            self.assertEqual(fetch("abcdefghijk",Bad())[1],"yt-dlp")

    @patch.dict(os.environ,{"SUPADATA_API_KEY":"test-only"})
    @patch("requests.get")
    def test_hosted_timestamps(self,get):
        get.return_value=Mock(status_code=200)
        get.return_value.json.return_value={"content":[{"text":"hello","offset":500,"duration":1500}]}
        rows,provider,errors=fetch("abcdefghijk",API())
        self.assertEqual(provider,"supadata")
        self.assertEqual(rows,[{"text":"hello","start":.5,"duration":1.5}])
        self.assertEqual(get.call_args.kwargs["params"]["mode"],"native")
        self.assertFalse(errors)

    @patch.dict(os.environ,{"SUPADATA_API_KEY":"test-only"})
    @patch("requests.get")
    def test_hosted_quota(self,get):
        get.return_value=Mock(status_code=402)
        rows,provider,errors=fetch("abcdefghijk",API())
        self.assertEqual(rows,[])
        self.assertIsNone(provider)
        self.assertEqual(errors[0]["category"],"hosted_quota")
