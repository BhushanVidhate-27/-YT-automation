import unittest
import tempfile
from pathlib import Path
from PIL import Image
import json
from house_style import validate_packaging
from youtube_packaging import editorial_thumbnail

class HouseStyleTests(unittest.TestCase):
    def test_thumbnail(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"scene.jpg";q=Path(td)/"thumb.jpg"
            Image.new("RGB",(1024,576),(99,120,150)).save(p)
            editorial_thumbnail(p,q,"NO FRIDGE?")
            with Image.open(q) as im:self.assertEqual(im.size,(1920,1080))
            self.assertLess(q.stat().st_size,2000000)
    def test_bank(self):
        topics=json.loads(Path("original_history_topics.json").read_text())
        self.assertEqual(len(topics),50)
        self.assertEqual(len({t["topic"] for t in topics}),50)
    def test_language_partition_and_exhaustion(self):
        from house_style import choose_topic
        selections={}
        for lang in ("hi","en"):
            ids=set();titles=set()
            for i in range(25):
                topic=choose_topic(lang,titles,str(i),ids)
                self.assertIsNotNone(topic)
                self.assertNotIn(topic["id"],ids)
                ids.add(topic["id"]);titles.add(topic["topic"])
            self.assertIsNone(choose_topic(lang,titles,"999",ids))
            selections[lang]=ids
        self.assertFalse(selections["hi"] & selections["en"])
        self.assertEqual(len(selections["hi"] | selections["en"]),50)
    def test_packaging(self):
        item=validate_packaging({"title":"How did people stay cool?","description":"An original look at everyday cooling methods before electric fans.","thumbnail_text":"NO FAN?","hashtags":["#History","#AncientLife","#Animation"],"tags":["history","ancient life","cooling","animated history"],"frame_index":0},"en",True,2)
        self.assertIn("#Shorts",item["title"])
        self.assertIn("#Shorts",item["hashtags"])
        with self.assertRaises(ValueError):
            validate_packaging({**item,"frame_index":3},"en",True,2)
