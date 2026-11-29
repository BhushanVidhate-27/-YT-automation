import unittest
from unittest.mock import patch
import adjusted_image_review as a

class AdjustmentTests(unittest.TestCase):
    def setUp(self):
        self.prior=[{"decision":"uncertain","defects":[]},{"decision":"uncertain","defects":[]}]
        self.ok={**{k:True for k in a.CHECKS},"minor_only":True,"evidence":"Visible subject performs required action."}

    def test_strict_floor(self):
        self.assertEqual([a.budget(n) for n in (0,9,10,99,100,101)],[0,0,1,9,10,10])

    @patch.dict("os.environ",{"ALLOW_ADJUSTED_IMAGES":"true"})
    def test_context_and_budget(self):
        self.assertIsNotNone(a.review(lambda *args,**kw:self.ok,"scene","image",self.prior,{},100,101))
        for check in a.CHECKS:
            bad={**self.ok,check:False}
            self.assertIsNone(a.review(lambda *args,**kw:bad,"scene","image",self.prior,{},100,101))
        rows={str(i):{"passed":True,"adjusted":True} for i in range(10)}
        self.assertIsNone(a.review(lambda *args,**kw:self.ok,"scene","image",self.prior,rows,100,101))
        self.assertIsNone(a.review(lambda *args,**kw:self.ok,"scene","image",None,{},100,101))

    @patch.dict("os.environ",{"ALLOW_ADJUSTED_IMAGES":"true"})
    def test_disputed_material_defect_requires_two_checks(self):
        prior=[{"decision":"reject","defects":[{"category":"watermark"}]},self.prior[1]]
        results=iter([self.ok,{**self.ok,"no_watermark":False}])
        self.assertIsNone(a.review(lambda *args,**kw:next(results),"scene","image",prior,{},100,101))
        prior[0]["defects"][0]["category"]="safety"
        self.assertIsNone(a.review(lambda *args,**kw: self.fail("must not review"),"scene","image",prior,{},100,101))

    @patch.dict("os.environ",{"ALLOW_ADJUSTED_IMAGES":"false"})
    def test_disabled(self):
        self.assertIsNone(a.review(lambda *args,**kw:self.fail("must not review"),"scene","image",self.prior,{},100,101))
