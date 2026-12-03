import os
import io
import json
from PIL import Image
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import documentary_v2 as d
from image_contracts import PromptBlocked


class LongPreviewRecovery(unittest.TestCase):
    def response(self,status,code=None,message=""):
        rows=[] if code is None else [{"code":code,"message":message}]
        return Mock(status_code=status,text=message,json=Mock(return_value={"errors":rows}))

    def test_provider_errors_are_classified_without_leaking_response_body(self):
        with self.assertRaisesRegex(d.LongImageRejected,r"scene 16: HTTP 400, codes=9001") as exc:
            d.check_cloudflare_image_response(self.response(400,9001,"sensitive provider text"),15)
        self.assertNotIn("sensitive",str(exc.exception))
        with self.assertRaisesRegex(RuntimeError,"inspect provider"):
            d.check_cloudflare_image_response(self.response(400),2)
        with self.assertRaises(PromptBlocked):
            d.check_cloudflare_image_response(self.response(400,8007,"safety refusal"),2)
        with self.assertRaisesRegex(RuntimeError,"check credentials"):
            d.check_cloudflare_image_response(self.response(401,1000,"token"),1)
        with self.assertRaisesRegex(RuntimeError,"configuration"):
            d.check_cloudflare_image_response(self.response(400,5007,"no such model"),1)
        with self.assertRaisesRegex(RuntimeError,"capacity unavailable"):
            d.check_cloudflare_image_response(self.response(429,3040,"capacity temporarily exceeded"),1)
        with self.assertRaises(d.ImageQuotaExhausted):
            d.check_cloudflare_image_response(self.response(429,1000,"rate limit"),1)

    def test_reject_one_scene_but_render_later_scenes_with_attribution(self):
        plan=[{"image_prompt":"a picture","narration":"a sentence",
               "subject":"forge","single_action":"hammers"} for _ in range(3)]
        with tempfile.TemporaryDirectory() as folder, patch.object(d,"WORK",Path(folder)), patch.dict(os.environ,{"EXPLAINER_MODE":"false"}):
            with patch.object(d,"image",side_effect=[Path("first.jpg"),d.LongImageRejected("bad scene"),Path("third.jpg")]) as image, \
                 patch.object(d.free_media,"source_image",return_value=(Path("middle.jpg"),{"title":"Archive sheet"})) as source:
                paths,generated,credits,cards=d.render_scene_images(plan,"Topic")
        self.assertEqual(image.call_count,3)
        self.assertEqual(source.call_args.args[0],"forge hammers")
        self.assertEqual(paths,[Path("first.jpg"),Path("middle.jpg"),Path("third.jpg")])
        self.assertEqual(generated,{0,2})
        self.assertEqual(credits,[{"scene":2,"title":"Archive sheet"}])
        self.assertEqual(cards,0)

    def test_strict_explainer_and_safety_refusals_do_not_use_substitutes(self):
        plan=[{"image_prompt":"picture","narration":"sentence"}]
        with patch.object(d.free_media,"source_image") as source:
            with patch.dict(os.environ,{"EXPLAINER_MODE":"true"}), patch.object(d,"image",side_effect=d.LongImageRejected("bad scene")):
                with self.assertRaisesRegex(RuntimeError,"needs approved original art"):
                    d.render_scene_images(plan,"Topic")
            with patch.dict(os.environ,{"EXPLAINER_MODE":"false"}), patch.object(d,"image",side_effect=PromptBlocked("blocked")):
                with self.assertRaises(PromptBlocked):
                    d.render_scene_images(plan,"Topic")
            source.assert_not_called()

    def test_cached_azure_provenance_does_not_store_the_private_endpoint(self):
        payload=io.BytesIO()
        Image.new("RGB",(300,300),"navy").save(payload,format="PNG")
        mock=Mock(status_code=200,headers={"content-type":"image/png"},content=payload.getvalue())
        with tempfile.TemporaryDirectory() as folder, patch.object(d,"WORK",Path(folder)), \
             patch.dict(os.environ,{"IMAGE_PROVIDER":"azure_vm","AZURE_VM_IMAGE_ENDPOINT":"https://example.invalid/private?sig=private"}), \
             patch.object(d.requests,"post",return_value=mock):
            img=d.image("An original watercolor of a stone arch.",0)
            provenance=json.loads(img.with_suffix(".source.json").read_text())
        self.assertEqual(provenance["provider"],"azure_vm")
        self.assertNotIn("endpoint",provenance)
        self.assertNotIn("private",json.dumps(provenance))

    def test_stable_same_run_topic_and_publish_disabled(self):
        self.assertEqual(d.selected_topic("Custom topic","123"),"Custom topic")
        with patch.object(d.random,"choice",side_effect=AssertionError("must not pick again")):
            self.assertIn(d.selected_topic("","123"),d.TOPICS)
            self.assertEqual(d.selected_topic("","123"),d.selected_topic(None,"123"))
        with patch.dict(os.environ,{"PUBLISH":"true"}):
            with self.assertRaisesRegex(RuntimeError,"Publishing blocked"):
                d.main()
