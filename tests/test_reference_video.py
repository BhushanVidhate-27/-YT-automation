"""No-network regression tests for the image-first reference-consistency pipeline."""
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image, ImageDraw
import reference_video as rv

DNA={
    "line_style":"Thin hand-drawn variable black outlines with rounded clean strokes",
    "palette":"Muted earthy gold and blue with careful warm skin-tone contrasts",
    "background_rules":"Illustrated textured paper and stylized landscape with soft boulders",
    "framing":"Medium camera shots with occasional wider and close-up compositions",
    "character_bible":"Original small stick-figure explorer, black shaggy fringe, red scarf, "
                       "off-white eyes, long thin arms, short legs, same brown tunic in each scene",
    "expression_rules":"Oversized expressive eyes, quick eyebrow arcs, visible reaction poses",
    "lighting":"Warm directional late-afternoon soft sunlight with understated cool shadows",
    "texture_rules":"Subtle pencil grain and soft painted background material, no photorealism",
    "negative_prompt":"No logos, reference copyrighted characters, watermarks, writing or captions",
}

def picture_bytes():
    im=Image.new("RGB",(640,640),(237,216,172))
    d=ImageDraw.Draw(im)
    for i in range(60):
        d.line([(i*13%640,0),((i*17+210)%640,640)],
               fill=(50+i%80,90+i%60,100),width=4)
    buf=io.BytesIO();im.save(buf,format="PNG");return buf.getvalue()

def bundle():
    png=picture_bytes()
    pics=[{"id":"ref"+str(i),"name":str(i)+".png","source_sha256":rv.hashlib.sha256(png).hexdigest(),
           "mime_type":"image/png","data":png,"width":640,"height":640,"url":"https://example.invalid/ref"}
          for i in range(3)]
    manifest={"reference_folder_id":rv.REFERENCE_FOLDER,
              "images":[{k:x[k] for k in ("id","name","source_sha256","width","height","url")} for x in pics]}
    manifest["reference_lock_sha256"]=rv.sha(manifest)
    return {"images":pics,"manifest":manifest}

class ImageFirstReferenceTests(unittest.TestCase):
    def test_cannot_publish_while_drive_uploads_are_incomplete(self):
        with patch.dict(os.environ,{"REFERENCE_ASSETS_READY":"false"}):
            with self.assertRaisesRegex(rv.ReferencesNotReady,"still being uploaded"):
                rv.require_ready()
    def test_cannot_spend_on_images_without_explicit_approval(self):
        # This tests the Gemini billing gate, not the configured production provider.
        with patch.dict(os.environ,{"ENABLE_PAID_IMAGE_API":"false",
                                   "REFERENCE_IMAGE_PROVIDER":"gemini",
                                   "GEMINI_API_KEY":"dummy"}), \
             patch("urllib.request.urlopen") as network:
            with self.assertRaises(rv.ImageGenerationNotConfigured):
                rv.create_image("Make a picture",[])
            network.assert_not_called()

    def test_cloudflare_requires_real_references_without_paid_gemini(self):
        with patch.dict(os.environ,{"REFERENCE_IMAGE_PROVIDER":"cloudflare",
                                   "ENABLE_PAID_IMAGE_API":"false",
                                   "CLOUDFLARE_ACCOUNT_ID":"test-account",
                                   "CLOUDFLARE_API_TOKEN":"test-token",
                                   "GEMINI_API_KEY":"dummy"}), \
             patch("requests.post") as network:
            with self.assertRaisesRegex(ValueError,"Real reference images required"):
                rv.create_image("Make a picture",[])
            network.assert_not_called()
    def test_cloudflare_error_has_sanitized_provider_diagnostics(self):
        with patch.dict(os.environ,{"CLOUDFLARE_ACCOUNT_ID":"test-account",
                                   "CLOUDFLARE_API_TOKEN":"test-token"}), \
             patch.object(rv,"_CF_CALLS",0), patch("requests.post") as network:
            response=network.return_value
            response.status_code=400
            response.json.return_value={"errors":[{"code":1234,"message":
                "Invalid input test-token https://example.invalid/test-account"}]}
            with self.assertRaises(rv.ImageGenerationNotConfigured) as error:
                rv.cloudflare_reference_image("Draw a scene",[("image/png",picture_bytes())],"portrait")
            message=str(error.exception)
            self.assertIn("HTTP 400",message)
            self.assertIn("1234",message)
            self.assertIn("Invalid input",message)
            self.assertNotIn("test-token",message)
            self.assertNotIn("test-account",message)

    def test_qc_distinguishes_scene_props_from_permanent_identity(self):
        with patch.object(rv,"generate_json",return_value={
            "character_consistent":True,"matches_action":True,"essential_props_correct":True,
            "minor_visual_variation":False,"issues":[]}) as model:
            rv.consistency_review(bundle(),{"dna":DNA},
                {"image_prompt":"The explorer sits beside a campfire.","narration":"They found warmth."},
                picture_bytes(),picture_bytes())
        self.assertIn("Anchor props are not mandatory",model.call_args.args[0])
        self.assertIn("temporary props",model.call_args.args[0])

    def test_minor_visual_budget_and_hard_story_gates(self):
        for scenes, budget in ((0,0),(1,1),(8,1),(18,1),(20,2),(100,10)):
            self.assertEqual(rv.minor_visual_budget(scenes),budget)
        verdict={"character_consistent":True,"matches_action":True,
                 "essential_props_correct":True,"minor_visual_variation":True,
                 "issues":["Normal eyebrow and smile change"]}
        self.assertEqual(rv.visual_review_outcome(verdict),"minor_visual")
        for gate in ("character_consistent","matches_action","essential_props_correct"):
            for result in (False,None):
                with self.subTest(gate=gate,result=result),self.assertRaises(ValueError):
                    rv.visual_review_outcome({**verdict,gate:result})
        with self.assertRaises(ValueError):
            rv.visual_review_outcome({**verdict,"minor_visual_variation":False})

    def test_drive_image_selection_stable_and_not_folder_screenshots_by_link_only(self):
        rows=[{"id":str(i),"name":f"{i}.png","mimeType":"image/png","size":"1234"} for i in range(5)]
        rows.append({"id":"bad","name":"script.pdf","mimeType":"application/pdf","size":"100"})
        with patch.dict(os.environ,{"REFERENCE_IMAGE_IDS":"3,2,1"}):
            self.assertEqual([r["id"] for r in rv.select_reference_rows(rows)],["3","2","1"])
    def test_real_image_bytes_in_visual_dna_and_immutable_storyboard(self):
        refs=bundle()
        shots=[{"narration":"A confused explorer found a dancing umbrella.",
                "action":"Explorer chased the umbrella across the field."}]
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(rv,"generate_json",return_value=DNA) as get:
                lock=rv.build_visual_lock(refs,folder)
            self.assertTrue(get.call_args.kwargs["reference_images"][0]["data"].startswith(b"\x89PNG"))
            self.assertEqual(len(lock["style_lock_sha256"]),64)
            scene={"shots":[{"scene_id":0,"image_prompt":
                       "An original cartoon explorer in a brown tunic and red scarf "
                       "chasing a dancing umbrella across textured golden hills "
                       "with exaggerated surprised expression and hand-drawn outlines.",
                        "composition":"Wide field camera with unobstructed clear subject",
                        "emotion":"Shocked and amused"}]}
            with patch.object(rv,"generate_json",return_value=scene) as mock:
                out=rv.storyboard(shots,lock,refs,folder)
            self.assertEqual(out["style_lock_sha256"],lock["style_lock_sha256"])
            self.assertEqual(out["shots"][0]["scene_id"],0)
            self.assertTrue(mock.call_args.kwargs["reference_images"])
            self.assertTrue((Path(folder)/"scene_prompts.json").is_file())
    def test_storyboard_normalizes_numeric_ids_and_reorders_without_guessing(self):
        numbered=[{"scene_id":0},{"scene_id":1}]
        prompt="One original stick figure sits by a small campfire under a rock shelter."
        shot={"image_prompt":prompt,"composition":"Wide view","emotion":"Curious"}
        result=rv.validate_shots({"shots":[{**shot,"scene_id":"1"},{**shot,"scene_id":"0"}]},numbered)
        self.assertEqual([x["scene_id"] for x in result],[0,1])
        with self.assertRaisesRegex(ValueError,"duplicated"):
            rv.validate_shots({"shots":[{**shot,"scene_id":0},{**shot,"scene_id":0}]},numbered)

    def test_storyboard_retries_bad_schema_without_changing_narration(self):
        refs=bundle()
        scenes=[{"narration":"An ancient person sits beside a fire.","action":"Sit near campfire"}]
        prompt="One original stick figure sits by a small campfire under a rock shelter."
        valid={"shots":[{"scene_id":"0","image_prompt":prompt,"composition":"Wide view","emotion":"Curious"}]}
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(rv,"generate_json",return_value=DNA):
                lock=rv.build_visual_lock(refs,folder)
            with patch.object(rv,"generate_json",side_effect=[{"shots":[{"scene_id":1}]},valid]) as mock:
                out=rv.storyboard(scenes,lock,refs,folder)
            self.assertEqual(mock.call_count,2)
            self.assertEqual(out["shots"][0]["narration"],scenes[0]["narration"])
            self.assertEqual(out["shots"][0]["scene_id"],0)

    def test_image_qc_repairs_bad_scene_using_actual_previous_image(self):
        refs=bundle()
        png=picture_bytes()
        scenes=[{"narration":"An ancient person sits beside a fire."}]
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(rv,"generate_json",return_value=DNA):
                lock=rv.build_visual_lock(refs,folder)
            plan={"shots":[{"scene_id":0,"image_prompt":"Sitting by a campfire",
                            "narration":scenes[0]["narration"],"composition":"Wide","emotion":"Curious"}]}
            with patch.object(rv,"assert_image_authorized"), \
                 patch.object(rv,"load_references",return_value=refs), \
                 patch.object(rv,"storyboard",return_value=plan), \
                 patch.object(rv,"create_image",return_value=png) as generate, \
                 patch.object(rv,"consistency_review",side_effect=[ValueError("Campfire missing"),rv.SceneReview("pass")]) as review:
                files=rv.render_still_assets(scenes,folder,locked_style=lock)
            self.assertEqual(len(files),1)
            self.assertEqual(review.call_count,2)
            self.assertEqual(generate.call_count,3)
            repair=generate.call_args.args
            self.assertIn("Campfire missing",repair[0])
            self.assertEqual(len(repair[1]),2)
            self.assertTrue(repair[1][1][1])
            audit=json.loads((Path(folder)/"scene_qc_attempts.json").read_text())
            self.assertEqual([x["passed"] for x in audit],[False,True])

    def test_resume_keeps_anchor_and_reuses_accepted_scene_bytes(self):
        refs=bundle()
        png=picture_bytes()
        scenes=[{"narration":"The ancient person sits beside a fire."},
                {"narration":"Then the person carries a burning branch."},
                {"narration":"The group warms up."}]
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)
            with patch.object(rv,"generate_json",return_value=DNA):
                lock=rv.build_visual_lock(refs,out)
            plan={"style_lock_sha256":lock["style_lock_sha256"],
                  "reference_lock_sha256":lock["reference_lock_sha256"],
                  "orientation":"portrait",
                  "shots":[{"scene_id":i,"image_prompt":"An ancient stick figure beside a fire with thin limbs.",
                            "narration":row["narration"],"composition":"Wide","emotion":"Curious",
                            "style_lock_sha256":lock["style_lock_sha256"]} for i,row in enumerate(scenes)]}
            rv.write_json(out/"scene_prompts.json",plan)
            (out/"character_anchor.png").write_bytes(png)
            with patch.object(rv,"assert_image_authorized"), \
                 patch.object(rv,"load_references",return_value=refs), \
                 patch.object(rv,"create_image",return_value=png) as generate, \
                 patch.object(rv,"consistency_review",side_effect=[rv.SceneReview("minor_visual","visible line weight mismatch")]*5+[rv.SceneReview("pass")]):
                with self.assertRaisesRegex(ValueError,"Scene 1 failed"):
                    rv.render_still_assets(scenes,out,locked_style=lock)
            saved=(out/"scene_000.jpg").read_bytes()
            self.assertFalse((out/"scene_001.jpg").exists())
            self.assertTrue((out/"scene_002.jpg").exists(), "later scenes must finish before the review hold")
            self.assertFalse((out/"scene_image_manifest.json").exists())
            audit=json.loads((out/"scene_qc_attempts.json").read_text())
            self.assertEqual(rv.repair_feedback(audit,1),"visible line weight mismatch")
            with patch.object(rv,"assert_image_authorized"), \
                 patch.object(rv,"load_references",return_value=refs), \
                 patch.object(rv,"storyboard",side_effect=AssertionError("Must reuse storyboard")), \
                 patch.object(rv,"create_image",return_value=png) as generate, \
                 patch.object(rv,"consistency_review",return_value=rv.SceneReview("pass")) as review:
                files=rv.render_still_assets(scenes,out,locked_style=lock)
                self.assertEqual(generate.call_count,1)
                self.assertEqual(review.call_count,1)
            self.assertEqual(len(files),3)
            self.assertEqual((out/"scene_000.jpg").read_bytes(),saved)
            self.assertEqual((out/"character_anchor.png").read_bytes(),png)
            self.assertEqual(rv.verify_scene_assets(out)["scene_count"],3)
            rows=json.loads((out/"scene_image_manifest.json").read_text())["scenes"]
            self.assertEqual([row["minor_visual"] for row in rows],[True,False,False])
            (out/"scene_000.jpg").write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError,"checksum"):
                rv.verify_scene_assets(out)

    def test_reference_changes_are_detected_before_publication(self):
        refs=bundle()
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(rv,"generate_json",return_value=DNA):
                lock=rv.build_visual_lock(refs,folder)
            changed={**lock,"reference_lock_sha256":"tampered"}
            with patch.object(rv,"assert_image_authorized"),patch.object(rv,"load_references",return_value=refs):
                with self.assertRaisesRegex(ValueError,"changed"):
                    rv.render_still_assets([],folder,locked_style=changed)


    def test_fast_repair_checks_every_scene_and_regenerates_only_the_rejection(self):
        from collections import Counter

        refs=bundle()
        png=picture_bytes()
        scenes=[{"narration":v} for v in ("Find a fire","Point down at it","Walk away")]
        counts=Counter()
        order=[]
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)
            with patch.object(rv,"generate_json",return_value=DNA):
                lock=rv.build_visual_lock(refs,out)
            plan={"style_lock_sha256":lock["style_lock_sha256"],
                  "reference_lock_sha256":lock["reference_lock_sha256"],
                  "orientation":"portrait",
                  "shots":[{"scene_id":i,"image_prompt":row["narration"],
                            "narration":row["narration"],"composition":"Wide","emotion":"Curious",
                            "style_lock_sha256":lock["style_lock_sha256"]} for i,row in enumerate(scenes)]}
            rv.write_json(out/"scene_prompts.json",plan)
            (out/"character_anchor.png").write_bytes(png)

            def assess(_bundle,_lock,shot,_image,_anchor):
                i=shot["scene_id"]
                counts[i]+=1
                order.append(i)
                if i==1 and counts[i]<=2:
                    raise ValueError("Required downward pointing action missing")
                return rv.SceneReview("pass")

            with patch.object(rv,"assert_image_authorized"), \
                 patch.object(rv,"load_references",return_value=refs), \
                 patch.object(rv,"storyboard",side_effect=AssertionError("Must use existing lock")), \
                 patch.object(rv,"create_image",return_value=png) as create, \
                 patch.object(rv,"consistency_review",side_effect=assess):
                result=rv.render_short_keyframes(scenes,out,locked_style=lock)
            self.assertEqual(order,[0,1,1,2,1])
            self.assertEqual(create.call_count,5)
            self.assertIn("extend",create.call_args.args[0])
            self.assertEqual(len(result),3)
            self.assertEqual(rv.verify_scene_assets(out)["scene_count"],3)

    def test_quota_or_unexpected_failure_is_not_a_rejected_scene_retry(self):
        from production_policy import RetryLater
        with patch.object(rv,"render_still_assets",side_effect=RetryLater("quota")) as render:
            with self.assertRaises(RetryLater):
                rv.render_short_keyframes([],None,locked_style=None)
            self.assertEqual(render.call_count,1)

if __name__=="__main__":
    unittest.main()
