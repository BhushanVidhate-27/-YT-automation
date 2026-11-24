import os
import unittest
from unittest.mock import patch,Mock
from shorts_reference_router import reference
class RouterTests(unittest.TestCase):
    @patch.dict(os.environ,{"SHORTS_REFERENCE_PROVIDER":"supadata","SUPADATA_API_KEY":"test"})
    @patch("shorts_reference_router.hosted")
    def test_primary(self,hosted):
        hosted.return_value=[{"text":"x","start":0,"duration":1}]
        analyze=Mock()
        item,errors=reference({"id":"abcdefghijk","seconds":30},analyze)
        self.assertEqual(item["provider"],"supadata")
        analyze.assert_not_called()
    @patch.dict(os.environ,{"SHORTS_REFERENCE_PROVIDER":"gemini"})
    def test_gemini(self):
        item,errors=reference({"id":"abcdefghijk","seconds":30},lambda *a:{"style":"3D"})
        self.assertEqual(item["provider"],"gemini")
    @patch.dict(os.environ,{"SHORTS_REFERENCE_PROVIDER":"auto","SUPADATA_API_KEY":""})
    def test_auto(self):
        item,errors=reference({"id":"abcdefghijk","seconds":30},lambda *a:{"style":"3D"})
        self.assertEqual(item["provider"],"gemini")
        self.assertEqual(errors[0]["category"],"hosted_key_missing")
