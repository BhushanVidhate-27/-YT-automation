import unittest
from unittest.mock import Mock, patch
import documentary_v2 as d


class DocumentaryTests(unittest.TestCase):
    def test_segment_preserves_every_sentence(self):
        text = "One city grew quickly. Water became scarce. Builders made canals. Families lived nearby. Traders arrived eventually."
        scenes = d.segment(text, target=2)
        self.assertEqual(" ".join(scenes), text)
        self.assertGreaterEqual(len(scenes), 1)

    def test_image_prompt_is_documentary_specific(self):
        self.assertIn("historical", d.STYLE.lower())

    @patch("documentary_v2.requests.post")
    def test_post_uses_bearer_header(self, mocked):
        mocked.return_value = Mock(status_code=200)
        response = d.post("https://example.org", {"Authorization": "Bearer example"}, {"prompt": "test"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(mocked.call_args.kwargs["headers"]["Authorization"], "Bearer example")

    @patch("documentary_v2.time.sleep")
    @patch("documentary_v2.requests.post")
    def test_post_retries_524(self, mocked, sleep):
        mocked.side_effect = [Mock(status_code=524), Mock(status_code=200)]
        self.assertEqual(d.post("https://example.org", {}, {}).status_code, 200)
        self.assertEqual(mocked.call_count, 2)
        sleep.assert_called_once()

    @patch("documentary_v2.time.sleep")
    @patch("documentary_v2.requests.post")
    def test_post_retries_429_with_retry_after(self, mocked, sleep):
        limited = Mock(status_code=429, headers={"Retry-After": "17"})
        success = Mock(status_code=200)
        mocked.side_effect = [limited, success]
        self.assertEqual(d.post("https://example.org", {}, {}).status_code, 200)
        self.assertEqual(mocked.call_count, 2)
        sleep.assert_called_once_with(17)

    @patch("documentary_v2.requests.post")
    def test_authentication_failure_is_not_retried(self, mocked):
        result = Mock(status_code=401)
        result.raise_for_status.side_effect = ValueError("Unauthorized")
        mocked.return_value = result
        with self.assertRaises(ValueError):
            d.post("https://example.org", {}, {})
        self.assertEqual(mocked.call_count, 1)


if __name__ == "__main__":
    unittest.main()
