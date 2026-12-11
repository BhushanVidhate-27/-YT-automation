import unittest
from unittest.mock import patch
import dholavira_reviewed_release as release


class ExistingOAuthGrantTest(unittest.TestCase):
    @patch.dict("os.environ", {"YOUTUBE_CLIENT_ID":"test-id", "YOUTUBE_CLIENT_SECRET":"test-secret",
                             "YOUTUBE_REFRESH_TOKEN":"test-token"}, clear=True)
    @patch("dholavira_reviewed_release.Request")
    @patch("dholavira_reviewed_release.Credentials")
    @patch("dholavira_reviewed_release.build")
    def test_only_pregranted_caption_scope_may_reach_youtube(self, build, creds, request):
        for grant in (None, [release.upload.UPLOAD_SCOPE, release.upload.READ_SCOPE]):
            with self.subTest(grant=grant):
                creds.return_value.granted_scopes=grant
                with self.assertRaisesRegex(RuntimeError, "CAPTION_SCOPE_NOT_GRANTED"):
                    release.existing_release_client()
        build.assert_not_called()
        creds.return_value.granted_scopes=[release.upload.CAPTION_SCOPE]
        self.assertIs(release.existing_release_client(),build.return_value)
        creds.return_value.refresh.assert_called_with(request.return_value)
        self.assertNotIn("scopes",creds.call_args.kwargs)
        self.assertEqual(build.call_args.kwargs["credentials"],creds.return_value)
