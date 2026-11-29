import tempfile,unittest
from pathlib import Path
from PIL import Image
from packaging_delivery import build_package,digest

class PackagingDeliveryTests(unittest.TestCase):
    def test_both_formats(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"thumb.jpg"
            for code,size in (("hs",(720,1280)),("es",(720,1280)),("hl",(1920,1080)),("el",(1920,1080))):
                Image.new("RGB",size,"white").save(p)
                report={"thumbnail_sha256":digest(p),"video_sha256":"video","title":"test","description":"desc","tags":["history"]}
                self.assertEqual(build_package(code,"123",report,p)["thumbnail_size"],list(size))
                with self.assertRaises(ValueError):build_package(code,"123",{**report,"thumbnail_sha256":"wrong"},p)
    def test_square_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"thumb.jpg"
            Image.new("RGB",(720,720)).save(p)
            with self.assertRaises(ValueError):build_package("el","123",{"thumbnail_sha256":digest(p)},p)
