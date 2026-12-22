import io
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image, ImageDraw

import long_thumbnail_experiments as exp
import long_thumbnail_art_provider as provider


def spec(lang="en"):
    return dict(channel_id="UC"+"x"*22,lang=lang,title="Did early humans keep one partner?",
                label="One Partner?" if lang == "en" else "एक साथी?",
                art_brief="A prehistoric camp and original stick figures; the evidence is an ancient burial.",
                comment="Which clue surprised you most?" if lang == "en" else "कौन सा सुराग सबसे दिलचस्प था?")


def artwork(index):
    im = Image.new("RGB", (768, 512), ("#2a3f50", "#414734", "#884b4e")[index])
    draw=ImageDraw.Draw(im)
    if index==0:
        draw.polygon([(230,100),(736,336),(362,508),(105,339)],fill="#ffd17a")
        draw.ellipse((406,67,692,346),fill="#13212b")
    elif index==1:
        draw.rectangle((492,28,762,497),fill="#ebbd87")
        draw.line([(10,60),(618,480),(723,84)],fill="#243748",width=65)
    else:
        draw.ellipse((104,113,540,457),fill="#fae9ac")
        draw.polygon([(724,20),(604,483),(357,342)],fill="#252835")
    return im


def fixture(root):
    ledger=root/"ledger";ledger.mkdir()
    art=root/"art";art.mkdir()
    for i,angle in enumerate(exp.ANGLES):
        artwork(i).save(art/(angle+".jpg"))
    pack=root/"studio"
    exp.pack(spec(),pack,ledger,art_dir=art)
    return ledger,art,pack


def result_for(pack_dir, slot="B", status="winner", video="abcdef12345"):
    r=exp.read_json(pack_dir/"result-template.json")
    r.update(status=status,winner=slot,video_id=video,
             watch_time_share={k:40 if k==slot else 30 for k in "ABC"})
    if slot is None:
        r["watch_time_share"]={"A":33,"B":33,"C":34}
    return r


class Experiments(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory()
        self.root=Path(self.t.name)
        self.ledger,self.art,self.pack=fixture(self.root)
        self.m=exp.read_json(self.pack/"manifest.json")

    def tearDown(self):
        self.t.cleanup()

    def test_pack(self):
        self.assertEqual([v["style"] for v in self.m["variants"]], list(exp.ANGLES))
        for v in self.m["variants"]:
            with Image.open(self.pack/v["file"]) as im:
                self.assertEqual((im.size,im.format),((1280,720),"JPEG"))
        checklist=(self.pack/"STUDIO.txt").read_text()
        self.assertIn(spec()["comment"],checklist)
        self.assertIn("Show how many viewers like this video",checklist)
        self.assertIn("Thumbnail only",checklist)

    def test_hindi_shaping(self):
        p=exp.pack(spec("hi"),self.root/"hindi",self.ledger,art_dir=self.art)
        self.assertEqual(p["variants"][0]["label"],"एक साथी?")

    def test_duplicate_art_rejected(self):
        (self.art/"emotion.jpg").write_bytes((self.art/"control.jpg").read_bytes())
        with self.assertRaisesRegex(ValueError,"too similar"):
            exp.pack(spec(),self.root/"duplicate",self.ledger,art_dir=self.art)
        self.assertFalse((self.root/"duplicate").exists())

    def test_provenance_status_and_metrics_gate(self):
        r=result_for(self.pack)
        for k,bad in [("status","active"),("scope","title-and-thumbnail"),("source","sequential-api"),
                      ("lang","hi"),("title","Changed title"),("channel_id","UC"+"z"*22),
                      ("watch_time_share",{"A":60,"B":30,"C":10}),("variant_sha256",{}),
                      ("winner","D")]:
            with self.subTest(k=k):
                with self.assertRaises(ValueError):
                    exp.validate_result(self.m,{**r,k:bad})
        for status in ("performed_same","inconclusive"):
            no_win=result_for(self.pack,slot=None,status=status)
            exp.validate_result(self.m,no_win)
            with self.assertRaises(ValueError):
                exp.validate_result(self.m,{**no_win,"winner":"C"})

    def test_manual_import_and_learn_only_after_independent_wins(self):
        r=self.root/"result.json"
        exp.write(r,result_for(self.pack))
        exp.record(self.pack/"manifest.json",r,self.ledger,self.root/"import1")
        receipt=next((self.root/"import1").glob("[0-9a-f]*.json"))
        (self.ledger/receipt.name).write_bytes(receipt.read_bytes())
        self.assertEqual(exp.recommend(exp.load_ledger(self.ledger),spec()["channel_id"],"en")["primary"],"control")
        with self.assertRaisesRegex(ValueError,"already logged"):
            exp.record(self.pack/"manifest.json",r,self.ledger,self.root/"no")
        next_pack=self.root/"different"
        v={**spec(),"title":"How early humans recognized families?"}
        exp.pack(v,next_pack,self.ledger,art_dir=self.art)
        exp.write(r,result_for(next_pack,video="abcdef12346"))
        exp.record(next_pack/"manifest.json",r,self.ledger,self.root/"import2")
        receipt=next((self.root/"import2").glob("[0-9a-f]*.json"))
        (self.ledger/receipt.name).write_bytes(receipt.read_bytes())
        later=exp.pack(spec(),self.root/"later",self.ledger,art_dir=self.art)
        self.assertEqual(later["variants"][0]["style"],"evidence")
        self.assertEqual(set(v["style"] for v in later["variants"]),set(exp.ANGLES))
        self.assertEqual(exp.recommend(exp.load_ledger(self.ledger),spec()["channel_id"],"hi")["primary"],"control")
        self.assertEqual(exp.recommend(exp.load_ledger(self.ledger),"UC"+"z"*22,"en")["primary"],"control")

    def test_import_rejects_changed_file(self):
        (self.pack/self.m["variants"][0]["file"]).write_bytes(b"wrong")
        r=self.root/"result.json"
        exp.write(r,result_for(self.pack))
        with self.assertRaisesRegex(ValueError,"does not match"):
            exp.record(self.pack/"manifest.json",r,self.ledger,self.root/"no")

    def test_mock_generator_distinct_prompts_and_request_budget(self):
        class Http:
            def __init__(self):self.calls=[]
            def post(self, url, **kw):
                self.calls.append((url,kw))
                b=io.BytesIO()
                artwork(len(self.calls)-1).save(b,format="PNG")
                raw=b.getvalue()
                class Response:
                    status_code=200
                    headers={"content-type":"image/png"}
                    def __enter__(self):return self
                    def __exit__(self,*args):return False
                    def iter_content(self,chunk_size): yield raw
                return Response()
        h=Http()
        gen=provider.cloudflare_thumbnail_generator(self.art,"e"*32,"test-token",h)
        exp.pack(spec(),self.root/"generated",self.ledger,generator=gen)
        self.assertEqual(len(h.calls),3)
        self.assertEqual(len({x[1]["json"]["prompt"] for x in h.calls}),3)
        self.assertTrue(all(x[1]["allow_redirects"] is False for x in h.calls))
        with self.assertRaisesRegex(ValueError,"three ordered"):
            gen("do not spend",3)

    def test_refusal_stops_without_retry(self):
        class Http:
            count=0
            def post(self,*a,**k):
                self.count+=1
                return self
            status_code=429
            def __enter__(self):return self
            def __exit__(self,*a):return False
        h=Http()
        gen=provider.cloudflare_thumbnail_generator(self.art,"e"*32,"test-token",h)
        with self.assertRaisesRegex(RuntimeError,"429"):
            exp.pack(spec(),self.root/"not-generated",self.ledger,generator=gen)
        self.assertEqual(h.count,1)


if __name__ == "__main__":
    unittest.main()
