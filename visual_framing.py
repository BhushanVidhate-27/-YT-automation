"""Offline framing and scene review for documentary source art."""
import json
from pathlib import Path
from textwrap import wrap

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

RESAMPLE = Image.Resampling.LANCZOS
FRAMING_VERSION = "v2"

def frame_scene(image, size):
    """Keep wide/portrait compositions intact inside the renderer's camera sweep."""
    image = ImageOps.exif_transpose(image).convert("RGB")
    width, height = size
    source_ratio = image.width / image.height
    target_ratio = width / height
    retained = min(source_ratio / target_ratio, target_ratio / source_ratio)
    if retained >= .93:
        return ImageOps.fit(image, size, method=RESAMPLE), "near-native"
    # At the existing 1.12x sweep, no pan removes more than 10.8% of
    # frame width on one edge or 5.4% vertically with its centered Y.
    background = ImageOps.fit(image, size, method=RESAMPLE).filter(
        ImageFilter.GaussianBlur(max(8, height * .035)))
    background = ImageEnhance.Brightness(background).enhance(.56)
    foreground = ImageOps.contain(
        image, (max(1, int(width*.76)), max(1, int(height*.86))), method=RESAMPLE)
    at = ((width-foreground.width)//2, (height-foreground.height)//2)
    background.paste(foreground, at)
    return background, "composition-preserved"

def _fingerprint(image):
    gray = image.convert("L").resize((9,8), RESAMPLE)
    return sum((gray.getpixel((x,y)) > gray.getpixel((x+1,y))) << (y*8+x)
               for y in range(8) for x in range(8))

def _font(points):
    try:
        return ImageFont.truetype("DejaVuSans.ttf", points)
    except OSError:
        return ImageFont.load_default()

def make_scene_review(images, plan, out, output_size):
    """Flag probable duplicates and framing risks, without pretending to judge facts."""
    if len(images) != len(plan) or not images:
        raise ValueError("Review must cover every planned scene")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    tw, th = 380, 218
    columns = min(3, len(plan))
    rows = (len(plan)+columns-1)//columns
    sheet = Image.new("RGB",(columns*tw,rows*(th+112)), "#13202d")
    draw = ImageDraw.Draw(sheet)
    entries, fingerprints = [], []
    for i,(path,scene) in enumerate(zip(images,plan)):
        with Image.open(path) as src:
            image = ImageOps.exif_transpose(src).convert("RGB")
        fh = round(344 * output_size[1] / output_size[0])
        thumb, treatment = frame_scene(image, (344,fh))
        x,y=(i%columns)*tw+18,(i//columns)*(th+112)+12
        sheet.paste(thumb,(x,y))
        fp=_fingerprint(image)
        possible=[j+1 for j,p in enumerate(fingerprints) if (fp ^ p).bit_count() <= 4]
        fingerprints.append(fp)
        visual = str(scene.get("subject") or "No subject specified").strip()
        script = str(scene.get("narration") or "").strip()
        draw.text((x,y+th-13),f"{i+1:02d}  {visual[:42]}",font=_font(15),fill="#fafafa")
        for n,line in enumerate(wrap(script, width=49)[:3]):
            draw.text((x,y+th+11+n*17),line,font=_font(13),fill="#bfd0df")
        label = ("Possible duplicate: " + ", ".join(map(str,possible[:4]))) if possible else treatment
        draw.text((x,y+th+69),label,font=_font(12),fill="#ffc987" if possible else "#bfd0df")
        entries.append({"scene":i+1,"subject":visual,"narration":script,
                        "source_size":list(image.size),"framing":treatment,
                        "possible_duplicate_of":possible})
    sheet.save(out/"scene-review.jpg", quality=90, optimize=True)
    report={"version":FRAMING_VERSION,"review_limit":"Duplicate hints are heuristic; review depicted action against narration.",
            "scenes":entries}
    (out/"scene-review.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    return {"contact_sheet":"scene-review.jpg","scene_report":"scene-review.json",
            "protected_frames":sum(x["framing"]=="composition-preserved" for x in entries),
            "possible_duplicate_scenes":sum(bool(x["possible_duplicate_of"]) for x in entries)}
