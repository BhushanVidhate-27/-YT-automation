from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import youtube_uploader
from zernio_uploader import ZernioUploader


class ZernioTests(unittest.TestCase):
    def test_submit_explicit_private_with_synthetic_disclosure(self):
        with patch.dict("os.environ", ZERNIO_API_KEY="test", ZERNIO_YOUTUBE_ACCOUNT_ID="a" * 24):
            transport = ZernioUploader()
        transport.request = Mock(return_value={"post": {"_id": "b" * 24}})
        transport.submit("https://media.test/movie.mp4", "https://media.test/thumb.jpg",
                         "Documentary", "Description", ["history"], "stable-key")
        method, path, body = transport.request.call_args.args
        self.assertEqual((method, path), ("POST", "/posts"))
        youtube = body["platforms"][0]["platformSpecificData"]
        self.assertEqual(youtube["visibility"], "private")
        self.assertIs(youtube["containsSyntheticMedia"], True)
        self.assertNotIn("scheduledFor", body)
        self.assertEqual(transport.request.call_args.kwargs["key"], "stable-key")

    @patch("youtube_uploader.update_manifest")
    def test_timeout_retries_same_key_without_reuploading_media(self, update):
        transport = Mock(account="a" * 24)
        transport.upload_media.return_value = "https://media.test/movie.mp4"
        transport.submit.side_effect = [RuntimeError("timed out"), {"_id": "b" * 24}]
        transport.youtube_id.return_value = "abcdefghijk"
        manifest = {}
        args = (transport, Mock(), {}, "en", Path("movie.mp4"), "Title",
                "Description", None, manifest, "manifest-id")
        with self.assertRaisesRegex(RuntimeError, "timed out"):
            youtube_uploader.upload_via_zernio(*args)
        saved_key = manifest["zernio_pending"]["en"]["key"]
        self.assertEqual(youtube_uploader.upload_via_zernio(*args), "abcdefghijk")
        self.assertEqual([call.args[-1] for call in transport.submit.call_args_list],
                         [saved_key, saved_key])
        transport.upload_media.assert_called_once()
        self.assertEqual(manifest["zernio_pending"]["en"]["post_id"], "b" * 24)
        self.assertEqual(update.call_count, 2)

    @patch("youtube_uploader.update_manifest")
    def test_pending_post_resumes_by_id(self, update):
        transport = Mock(account="a" * 24)
        transport.youtube_id.return_value = "abcdefghijk"
        manifest = {"zernio_pending": {"en": {"account": transport.account, "post_id": "b" * 24}}}
        video_id = youtube_uploader.upload_via_zernio(
            transport, Mock(), {}, "en", Path("movie.mp4"), "Title", "Description",
            None, manifest, "manifest-id",
        )
        self.assertEqual(video_id, "abcdefghijk")
        transport.get_post.assert_called_once_with("b" * 24)
        transport.submit.assert_not_called()
        transport.upload_media.assert_not_called()
        update.assert_not_called()
