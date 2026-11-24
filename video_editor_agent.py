"""Mercury-driven video edit decisions with strict schema and safe rendering defaults.

The model selects shot treatment; it never executes shell commands.
"""
import json
from pathlib import Path
import production_standards as standards
import editorial_profiles as profiles

SHOT_TYPES = {"illustration", "timeline", "map", "chapter", "detail"}
CAMERA_TYPES = {"push_in", "pull_out", "pan_left", "pan_right", "hold"}
TRANSITIONS = {"cut", "fade"}
OVERLAY_TYPES = {"none", "date", "location", "chapter"}


def normalize_edit(data, count):
    """Validate and normalize one AI-generated edit decision per scene."""
    raw = data.get("edits", []) if isinstance(data, dict) else []
    if not isinstance(raw, list):
        raw = []
    lookup = {}
    for item in raw:
        if not isinstance(item, dict):
            continue
        try:
            index = int(item["index"])
        except (KeyError, TypeError, ValueError):
            continue
        if 0 <= index < count and index not in lookup:
            lookup[index] = item
    result = []
    for i in range(count):
        item = lookup.get(i, {})
        shot = str(item.get("shot_type", "illustration")).lower()
        camera = str(item.get("camera", "push_in")).lower()
        transition = str(item.get("transition", "cut")).lower()
        overlay = str(item.get("overlay_type", "none")).lower()
        if shot not in SHOT_TYPES: shot = "illustration"
        if camera not in CAMERA_TYPES: camera = "push_in"
        if transition not in TRANSITIONS: transition = "cut"
        if transition=="fade" and shot!="chapter": transition="cut"
        if overlay not in OVERLAY_TYPES: overlay = "none"
        text = str(item.get("overlay_text") or "").strip()
        # No content from an LLM can become an executable ffmpeg expression.
        text = "".join(c for c in text if c.isprintable())[:55]
        if overlay == "none": text = ""
        if not text: overlay = "none"
        result.append({
            "index": i,
            "shot_type": shot,
            "camera": camera,
            "transition": transition,
            "overlay_type": overlay,
            "overlay_text": text,
        })
    return result


def plan_edit(topic, scenes, visuals, ask, out_dir):
    """Create full episode edit instructions, in short affordable LLM batches."""
    output = Path(out_dir) / "edit_decisions.json"
    if output.exists():
        existing = json.loads(output.read_text(encoding="utf-8"))
        if len(existing) == len(scenes):
            return normalize_edit({"edits": existing}, len(scenes))
    collected = []
    for start in range(0, len(scenes), 6):
        rows = []
        for i in range(start, min(start + 6, len(scenes))):
            rows.append({
                "index": i, "narration": scenes[i][:460],
                "visual_kind": visuals[i].get("visual_kind", "illustration"),
                "image_prompt": visuals[i].get("image_prompt", "")[:160],
            })
        prompt = (
            "Act as a documentary video editor and animation director. "
            + standards.director_rules() + " "
            "You control ONLY declarative metadata, not rendering code. "
            "Select visually motivated camera direction, shot type and overlays for six "
            "consecutive scenes in an educational documentary on " + topic + ". "
            "Use emotion/story/rhythm before ornamental transitions. Default to hard cuts, "
            "and limit chapter dissolves to a few marked section boundaries. "
            "Use 16:9 title-safe zones: 10% top and sides, 15% bottom. "
            "Keep eye-trace and subject screen side consistent when possible. "
            "Use strong pacing and varied shots. Use map on geographic movement, timeline "
            "on chronology, detail on historically significant objects, chapter at "
            "major section changes, otherwise illustration. "
            "Camera choices: push_in, pull_out, pan_left, pan_right, hold. "
            "Transitions: cut, fade (reserve fade for major shifts). "
            "Overlay types: none, date, location, chapter. "
            "Use date/location ONLY if explicitly supported by narration. "
            "Do not invent historical dates, labels or quotations. "
            "Keep overlay text short (55 chars). Return JSON ONLY with "
            '{"edits":[{"index":0,"shot_type":"illustration","camera":"push_in",'
            '"transition":"cut","overlay_type":"none","overlay_text":""}]}. '
            "You MUST return exactly one item per supplied index. Scenes: "
            + json.dumps(rows, ensure_ascii=False)
        )
        reply = ask(prompt)
        collected.extend(normalize_edit(reply, len(scenes))[start:start + len(rows)])
    if len(collected) != len(scenes):
        raise ValueError("Editor plan does not cover every scene")
    output.write_text(json.dumps(collected, ensure_ascii=False, indent=2), encoding="utf-8")
    return collected


def camera_filter(camera, frame_count, fps=20, size=(1280,720)):
    """Trusted FFmpeg zoompan filter with cosine eased camera motion.

    Input art should be pre-upscaled to >=2x output resolution. All camera
    expressions are local trusted constants; no LLM filter text is accepted.
    """
    frames=max(1,int(frame_count))
    n=max(1,frames-1)
    progress="(1-cos(PI*on/"+str(n)+"))/2"
    options={
        "push_in":("1+0.10*"+progress,
                   "iw/2-(iw/zoom/2)","ih/2-(ih/zoom/2)"),
        "pull_out":("1.10-0.10*"+progress,
                    "iw/2-(iw/zoom/2)","ih/2-(ih/zoom/2)"),
        "pan_left":("1.12","max(0,iw-iw/zoom)*(1-"+progress+")",
                    "ih/2-(ih/zoom/2)"),
        "pan_right":("1.12","max(0,iw-iw/zoom)*"+progress,
                     "ih/2-(ih/zoom/2)"),
        "hold":("1.0","iw/2-(iw/zoom/2)","ih/2-(ih/zoom/2)"),
    }
    z,x,y=options.get(camera,options["push_in"])
    return ("zoompan=z='"+z+"':x='"+x+"':y='"+y+"':d=1:s="
            +str(size[0])+"x"+str(size[1])+":fps="+str(fps))

def overlay_image(path, shot, output, transparent_size=None):
    """Safe horizontal lower-third on a previously cropped 16:9 art layer."""
    if shot.get("overlay_type","none")=="none":
        return path
    from PIL import Image,ImageDraw,ImageFont
    if transparent_size is not None:
        im = Image.new("RGBA", transparent_size)
    else:
        with Image.open(path) as source:
            im = source.convert("RGB")
    width,height=im.size
    x1,y1,x2,y2=profiles.lower_third_box(width,height)
    draw=ImageDraw.Draw(im,"RGBA")
    draw.rounded_rectangle((x1,y1,x2,y2),radius=max(8,height//75),
                           fill=(10,22,30,215))
    size=max(18,round(height*.034))
    font=None
    for location in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                     "/System/Library/Fonts/Supplemental/Arial.ttf"):
        try:
            font=ImageFont.truetype(location,size)
            break
        except OSError:
            pass
    if font is None:font=ImageFont.load_default()
    label=str(shot.get("overlay_text") or "").replace("\n"," ")[:55]
    while label and draw.textbbox((0,0),label,font=font)[2]>x2-x1-round(width*.04):
        label=label[:-1]
    draw.text((x1+round(width*.025),y1+round(height*.032)),label,
              font=font,fill=(248,233,203))
    im.save(output,quality=92)
    return output
