import unittest
from export_youtube_metadata import handle_for, fetch_channel, format_export

class ExportTests(unittest.TestCase):
    def test_handle(self):
        self.assertEqual(handle_for("https://youtube.com/@factradar-1888?si=abc"), "@factradar-1888")
        self.assertEqual(handle_for("different-channel"), "@different-channel")
        with self.assertRaises(ValueError):
            handle_for("https://example.org/@factradar")

    def test_pagination_unicode_and_private_filter(self):
        ids = [f"v{i:010d}" for i in range(53)]
        pages = []
        batches = []
        def get(name, **query):
            if name == "channels":
                return {"items":[{"id":"channel", "snippet":{"title":"Channel"},
                        "contentDetails":{"relatedPlaylists":{"uploads":"uploads"}}}]}
            if name == "playlistItems":
                token = query.get("pageToken")
                pages.append(token)
                if token is None:
                    return {"items":[{"contentDetails":{"videoId":i}} for i in ids[:50]],
                            "nextPageToken":"page2"}
                return {"items":[{"contentDetails":{"videoId":i}} for i in ids[49:]]}
            batch = query["id"].split(",")
            batches.append(len(batch))
            return {"items":[dict(id=i, snippet=dict(channelId="channel", title="हिन्दी 🚆",
                    description="First line\nदूसरी पंक्ति", publishedAt="2026-12-03"),
                    status={"privacyStatus":"unlisted" if i==ids[-1] else "public"})
                    for i in batch]}
        c, rows, discovered = fetch_channel(get, "@test")
        self.assertEqual(pages, [None, "page2"])
        self.assertEqual(batches, [50, 3])
        self.assertEqual(discovered, 53)
        self.assertEqual(len(rows), 52)
        self.assertNotIn(ids[-1], {r["id"] for r in rows})
        self.assertIn("हिन्दी 🚆", format_export(c, rows, discovered, "@test"))
        self.assertIn("First line\nदूसरी पंक्ति", format_export(c, rows, discovered, "@test"))
