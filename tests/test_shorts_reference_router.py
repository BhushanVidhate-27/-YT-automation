import os
import unittest
from unittest.mock import patch
from shorts_reference_router import reference
class RouterTests(unittest.TestCase):
    @patch.dict(os.environ,{"SUPADATA_API_KEY":"test"})
    @patch("shorts_reference_router.hosted")
    def test_primary(self,hosted):
        hosted.return_value=[{"text":"x","start":0,"duration":1}]
        item,errors=reference({"id":"abcdefghijk","seconds":30})
        self.assertEqual(item["provider"],"supadata")
        self.assertFalse(errors)
    @patch.dict(os.environ,{"SUPADATA_API_KEY":""})
    def test_missing_key(self):
        item,errors=reference({"id":"abcdefghijk","seconds":30})
        self.assertIsNone(item)
        self.assertEqual(errors[0]["category"],"hosted_key_missing")
