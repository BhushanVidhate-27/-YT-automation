import unittest
from unittest.mock import Mock,patch
from shorts_upload import wait_processed,upload
class UploadTests(unittest.TestCase):
    def test_processed_public(self):
        yt=Mock()
        yt.videos().list().execute.return_value={"items":[{"status":{"privacyStatus":"public","uploadStatus":"processed"}}]}
        wait_processed(yt,"id")
    def test_private_rejected(self):
        yt=Mock()
        yt.videos().list().execute.return_value={"items":[{"status":{"privacyStatus":"private","uploadStatus":"processed"}}]}
        with self.assertRaises(RuntimeError):wait_processed(yt,"id")
    def test_rejected(self):
        yt=Mock()
        yt.videos().list().execute.return_value={"items":[{"status":{"privacyStatus":"public","uploadStatus":"rejected"}}]}
        with self.assertRaises(RuntimeError):wait_processed(yt,"id")
    def test_old_manifest_not_published(self):
        with self.assertRaises(ValueError):upload(None,"id",{"kind":"shorts","status":"UPLOADED_PRIVATE"},None)
    @patch("googleapiclient.http.MediaFileUpload")
    def test_insert_public(self,media):
        from shorts_upload import upload_public
        yt=Mock()
        yt.videos().insert().next_chunk.return_value=(None,{"id":"abc"})
        self.assertEqual(upload_public(yt,"short_hi.mp4","title","hi","marker"),"abc")
        args=yt.videos().insert.call_args.kwargs
        self.assertEqual(args["body"]["status"]["privacyStatus"],"public")
        self.assertEqual(args["body"]["snippet"]["defaultLanguage"],"hi")
