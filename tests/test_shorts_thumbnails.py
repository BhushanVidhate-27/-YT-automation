import unittest
from PIL import Image
from youtube_packaging import _font, _portrait_thumbnail_label


class ShortsThumbnailTests(unittest.TestCase):
    def _assert_in_mobile_crop(self, label, lang):
        source = Image.new("RGBA", (720, 1280), (92, 132, 158, 255))
        result = _portrait_thumbnail_label(source, label, lang)
        mobile = result.resize((180, 320), Image.Resampling.LANCZOS).convert("RGB")
        ink = [(x,y) for y in range(mobile.height) for x in range(mobile.width)
               if (lambda rgb: rgb[0]>=200 and rgb[1]>=175 and rgb[2]<=145)(mobile.getpixel((x,y)))]
        self.assertGreater(len(ink),100)
        self.assertGreaterEqual(min(y for _,y in ink),70)
        self.assertLess(max(y for _,y in ink),125)
        self.assertGreaterEqual(min(x for x,_ in ink),12)
        self.assertLess(max(x for x,_ in ink),168)
        self.assertEqual(result.getpixel((350,810)),source.getpixel((350,810)))
        return sorted(set(y for _,y in ink))

    def test_wraps_short_english_hook_in_crop_safe_area(self):
        rows=self._assert_in_mobile_crop("ANCIENT TRAP DOORS","en")
        self.assertTrue(any(b-a>2 for a,b in zip(rows,rows[1:])))

    @unittest.skipUnless("Devanagari" in str(getattr(_font(50,"hi"),"path","")),
                         "requires a Devanagari font")
    def test_hindi_hook_is_legible_at_mobile_scale(self):
        self._assert_in_mobile_crop("आग कैसे जली?","hi")
