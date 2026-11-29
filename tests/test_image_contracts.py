import base64,io,unittest,tempfile,json
from types import SimpleNamespace
from PIL import Image,ImageDraw
from image_contracts import *

class ContractTests(unittest.TestCase):
    def test_schnell_schema(self):
        self.assertEqual(schnell_payload("A stone channel",4),{"prompt":"A stone channel","steps":4})
        for bad in (0,9,4.2):
            with self.assertRaises(ValueError):schnell_payload("test",bad)
    def test_cost(self):
        self.assertEqual(estimated_schnell_neurons((1024,1024),6),76.8)
        self.assertEqual(estimated_schnell_neurons((1024,1024),4),57.6)
    def test_decode_actual_image(self):
        im=Image.new("RGB",(512,512),"white");ImageDraw.Draw(im).rectangle((0,0,250,250),fill="black")
        buf=io.BytesIO();im.save(buf,format="PNG")
        response=SimpleNamespace(headers={},json=lambda:{"success":True,"result":{"image":base64.b64encode(buf.getvalue()).decode()}})
        self.assertEqual(decode_image(response)[1],(512,512))
        response.json=lambda:{"success":False}
        with self.assertRaises(ValueError):decode_image(response)
    def test_safety_not_retried(self):
        self.assertTrue(safety_refused(SimpleNamespace(json=lambda:{"errors":[{"code":8007,"message":"blocked"}]})))
    def test_disagreement_does_not_regenerate(self):
        reject={"decision":"reject","defects":[{"category":"watermark","observation":"mark in lower right","correction":"review artwork"}]}
        results=iter([reject,{"decision":"pass","defects":[]}])
        with self.assertRaises(ReviewPending):review_contract(lambda *a,**kw:next(results),"scene","file")
    def test_two_confirmed_defects(self):
        reject={"decision":"reject","defects":[{"category":"missing_action","observation":"no channel","correction":"show channel"}]}
        self.assertFalse(review_contract(lambda *a,**kw:reject,"scene","file")["pass"])
    def test_safety_requires_inspection(self):
        reject={"decision":"reject","defects":[{"category":"safety","observation":"unsafe content","correction":"manual inspection"}]}
        with self.assertRaises(ReviewPending):review_contract(lambda *a,**kw:reject,"scene","file")
