import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import export_youtube_transcript as exporter


def track(track_id, language, kind="standard", **kwargs):
    return {"id": track_id, "snippet": dict(
        language=language, trackKind=kind, status="serving", **kwargs)}


class ExportTest(unittest.TestCase):
    def test_parse_all_normal_forms(self):
        for source in ("8g5x1OOsoXI", "https://youtu.be/8g5x1OOsoXI?si=example",
                       "https://www.youtube.com/watch?v=8g5x1OOsoXI",
                       "https://youtube.com/shorts/8g5x1OOsoXI"):
            self.assertEqual(exporter.parse_video(source), "8g5x1OOsoXI")

    def test_invalid_urls(self):
        for source in ("", "https://youtu.be.evil.test/8g5x1OOsoXI",
                       "https://www.youtube.com/watch?v=8g5x1OOsoXI&v=other",
                       "https://youtu.be@evil.test/8g5x1OOsoXI"):
            with self.assertRaises(ValueError):
                exporter.parse_video(source)

    def test_language_and_track_preference(self):
        items = [track("asr", "en", "ASR"), track("regional", "en-GB"),
                 track("human", "en"), track("draft", "hi", isDraft=True)]
        self.assertEqual(exporter.select_track(items, "en"), "human")
        self.assertEqual(exporter.select_track(items, "en-gb"), "regional")
        with self.assertRaisesRegex(ValueError, "No downloadable"):
            exporter.select_track(items, "hi")

    def test_mocked_export_writes_both_files(self):
        srt = "1\r\n00:00:03,400 --> 00:00:05,600\r\n<b>नमस्ते</b> &amp; welcome\r\n".encode()
        mocked = [b'{"access_token":"test"}',
                  json.dumps({"items": [track("caption/id", "hi")]}).encode(), srt]
        with TemporaryDirectory() as folder, patch.object(exporter, "request", side_effect=mocked) as req:
            output = Path(folder) / "export"
            exporter.export("8g5x1OOsoXI", "hi", ("id", "secret", "refresh"), output)
            self.assertEqual((output / "captions.srt").read_bytes(), srt)
            self.assertEqual((output / "transcript.txt").read_text(), "[00:00:03.400] नमस्ते & welcome\n")
            self.assertTrue(req.call_args_list[-1].args[0].endswith("/caption%2Fid?tfmt=srt"))

    def test_denied_export_does_not_create_output(self):
        mocked = [b'{"access_token":"test"}',
                  json.dumps({"items": [track("abc", "en")]}).encode(),
                  ValueError("Caption download returned HTTP 403.")]
        with TemporaryDirectory() as folder, patch.object(exporter, "request", side_effect=mocked):
            output = Path(folder) / "export"
            with self.assertRaisesRegex(ValueError, "403"):
                exporter.export("8g5x1OOsoXI", "en", ("id", "secret", "refresh"), output)
            self.assertFalse(output.exists())

    def test_error_payload_is_not_a_transcript(self):
        with self.assertRaises(ValueError):
            exporter.transcript_from_srt(b'{"error": "not a caption"}')
