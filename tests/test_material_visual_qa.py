import unittest
from PIL import Image
from visual_prompting import review_material_image, frame_landscape

class MaterialVisualTests(unittest.TestCase):
    def test_square_framing_keeps_entire_subject(self):
        im=Image.new("RGB",(512,512),"white")
        im.paste((255,0,0),(0,0,512,40))
        im.paste((0,0,255),(0,472,512,512))
        frame=frame_landscape(im,(1280,720))
        self.assertEqual(frame.size,(1280,720))
        self.assertEqual(frame.getpixel((640,5)),(255,0,0))
        self.assertEqual(frame.getpixel((640,715)),(0,0,255))
    def test_second_review_resolves_false_rejection(self):
        results=iter([{"pass":False,"issues":["Wrong aspect ratio"]},{"pass":True,"issues":[]}])
        self.assertTrue(review_material_image(lambda *a:next(results),"subject","file")["pass"])
    def test_material_defect_blocks(self):
        self.assertFalse(review_material_image(lambda *a:{"pass":False,"issues":["Missing central object"]},"subject","file")["pass"])
    def test_invalid_response_cannot_pass(self):
        self.assertFalse(review_material_image(lambda *a:{"pass":True},"subject","file")["pass"])
