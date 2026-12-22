"""Mercury-driven video edit decisions with strict schema and safe rendering defaults.

The model selects shot treatment; it never executes shell commands.
"""
import json
import hashlib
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
    """Direct scenes using actual subject/action/composition, not style boilerplate.

    Every shot choice is grounded in a supplied visual beat. Cache is keyed on
    all scene text and visual inputs so new scripts cannot inherit stale edits.
    """
    if len(visuals)!=len(scenes):
        raise ValueError("Editor needs the full visual plan for every scene")
    output=Path(out_dir)/"edit_decisions.json"
    stamp=Path(out_dir)/"edit_decisions.inputs.sha256"
    inputs={"version":2,"topic":topic,"scenes":scenes,"visuals":visuals}
    digest=hashlib.sha256(json.dumps(inputs,sort_keys=True,ensure_ascii=False).encode("utf-8")).hexdigest()
    if output.exists() and stamp.exists() and stamp.read_text().strip()==digest:
        try:
            existing=json.loads(output.read_text(encoding="utf-8"))
            if isinstance(existing,list) and len(existing)==len(scenes):
                return normalize_edit({"edits":existing},len(scenes))
        except (ValueError,OSError,TypeError):
            pass
    collected=[]
    for start in range(0,len(scenes),6):
        rows=[]
        for i in range(start,min(start+6,len(scenes))):
            visual=visuals[i]
            # The leading STYLE_BLOCK is repetitive. Removing it preserves
            # SUBJECT and ONE ACTION which old 160-char truncation hid.
            prompt_body=str(visual.get("image_prompt","")).replace(standards.STYLE_BLOCK,"").strip()
            rows.append({
                "index":i,
                "narration":scenes[i][:650],
                "preceding_beat":scenes[i-1][-170:] if i else "",
                "following_beat":scenes[i+1][:170] if i+1<len(scenes) else "",
                "subject":str(visual.get("subject",""))[:180],
                "single_action":str(visual.get("single_action",""))[:220],
                "shot_size":str(visual.get("shot_size","wide"))[:35],
                "visual_kind":str(visual.get("visual_kind","illustration"))[:50],
                "composition_and_lighting":prompt_body[:750],
            })
        prompt=(
            "ROLE: Senior picture editor for an original history documentary, "
            "working with a real storyboard and already recorded voice. "
            +standards.director_rules()+" "
            "The six actual visual beats below are your ONLY ground truth; "
            "do not hallucinate physical actions or camera movement not achievable "
            "by moving a camera over a single illustrated still. "
            "Choose cuts and a subtle camera treatment that reveal the specified "
            "subject, action and consequence in sequence; do NOT just alternate "
            "camera directions on every beat. Cuts must serve emotion, story and "
            "narration rhythm before stylistic variety. Avoid cutting away before "
            "a visually important demonstration finishes. The edit must follow the "
            "spoken idea; emphasize mechanisms, setting, artifacts and changes "
            "in time/geography using map/timeline/detail only when relevant. "
            "Keep the viewer's eye near the same visual area across adjacent cuts. "
            "Limit lower thirds to date, location or chapter information literally "
            "supported by supplied narration. If unsupported, choose none. "
            "Do not obscure the subject with a label and never fake dates or places. "
            "Default to hard cuts; chapter fade is only declarative metadata "
            "until the renderer genuinely supports it. "
            "Use only these camera enum values: push_in,pull_out,pan_left,pan_right,hold; "
            "shot types: illustration,timeline,map,chapter,detail; "
            "transition: cut or fade; overlay_type: none,date,location,chapter; "
            "overlay_text at most 55 characters. "
            'Return JSON ONLY: {"edits":[{"index":0,"shot_type":"illustration",'
            '"camera":"push_in","transition":"cut","overlay_type":"none",'
            '"overlay_text":""}]}. Include one edit for EVERY supplied index. '
            "Documentary topic: "+topic+". ACTUAL SCRIPT AND VISUAL BEATS: "
            +json.dumps(rows,ensure_ascii=False)
        )
        reply=ask(prompt)
        if not isinstance(reply,dict):
            raise ValueError("Editor did not return structured decisions")
        supplied={int(item["index"]) for item in reply.get("edits",[])
                  if isinstance(item,dict) and str(item.get("index","")).isdigit()}
        expected={row["index"] for row in rows}
        if not expected.issubset(supplied):
            raise ValueError("Editor omitted scene decisions; refusing generic defaults")
        collected.extend(normalize_edit(reply,len(scenes))[start:start+len(rows)])
    if len(collected)!=len(scenes):
        raise ValueError("Editor plan does not cover every scene")
    output.write_text(json.dumps(collected,ensure_ascii=False,indent=2),encoding="utf-8")
    stamp.write_text(digest,encoding="utf-8")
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
        "detail":("1.24+0.04*"+progress,
                  "iw/2-(iw/zoom/2)","ih/2-(ih/zoom/2)"),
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
