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
        with patch.dict(os.environ,{"ENABLE_PAID_IMAGE_API":"false",
                                   "GEMINI_API_KEY":"dummy"}):
            with self.assertRaises(rv.ImageGenerationNotConfigured):
                rv.create_image("Make a picture",[])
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
    def test_reference_changes_are_detected_before_publication(self):
        refs=bundle()
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(rv,"generate_json",return_value=DNA):
                lock=rv.build_visual_lock(refs,folder)
            changed={**lock,"reference_lock_sha256":"tampered"}
            with patch.object(rv,"assert_image_authorized"),patch.object(rv,"load_references",return_value=refs):
                with self.assertRaisesRegex(ValueError,"changed"):
                    rv.render_still_assets([],folder,locked_style=changed)

if __name__=="__main__":
    unittest.main()
