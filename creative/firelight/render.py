from pathlib import Path
import json, os, sys, time
sys.path.insert(0, str(Path('creative/new-shorts-dec05').resolve()))
import ancient_image_short as s
import shorts_google_voice as g

lang="en"
manifest=json.loads(Path("creative/firelight/brief.json").read_text())
if manifest.get("delivery") != "artifacts-only":
    raise SystemExit("Expected a review-only brief.")
b=s.brief(manifest["brief"])
if b["language"] != lang:
    raise SystemExit("Draft language did not match the selected job.")
a=Path("new-short-art")
a.mkdir(exist_ok=True)
assert not any(os.environ.get(key) for key in ("YOUTUBE_REFRESH_TOKEN","YOUTUBE_CLIENT_SECRET"))
measure=g.measure
def guarded_measure(samples, lines):
    for attempt in range(3):
        try:
            return measure(samples, lines)
        except g.VoiceUnavailable as ex:
            if attempt==2 or not any(str(ex).endswith(str(i)) for i in (500,502,503,504)):raise
            time.sleep(4*(attempt+1))
g.measure=guarded_measure
original_generate=g.generate_full
def directed(lines, language, **kwargs):
    kwargs['performance'] = ('Warm, intimate storyteller, as if talking to one friend after dark. Begin immediately. Slow slightly at the firelight reveal. Read every supplied line verbatim. '
                             'Do not add, omit, paraphrase or repeat any words. Keep the sentence pauses natural and audible.')
    return original_generate(lines, language, **kwargs)
g.generate_full=directed
from PIL import Image,ImageOps,ImageFilter,ImageEnhance
sheet=s.graphic(Path("creative/firelight/storyboard.png").read_bytes())
w,h=sheet.size
if abs(w/3-h/4)>4 or min(w//3,h//4)<320:
    raise ValueError(f"Expected a square-cell 3x4 sheet; got {sheet.size}")
for index in range(12):
    row,col=divmod(index,3)
    cell=sheet.crop((round(w*col/3)+2,round(h*row/4)+2,round(w*(col+1)/3)-2,round(h*(row+1)/4)-2))
    if index in {3,4,6,10,11}:
        bg=ImageOps.fit(cell,(576,1024)).filter(ImageFilter.GaussianBlur(29))
        bg=ImageEnhance.Brightness(bg).enhance(.68)
        # Wider visual information matters in the circle, split panel, and phone-down shots.
        # Fill vertical framing with the shot itself rather than cropping off either side.
        wide=ImageOps.fit(cell,(576,740),centering=(.5,.5))
        mask=Image.new("L",wide.size,255)
        from PIL import ImageDraw
        draw=ImageDraw.Draw(mask)
        for y in range(46):
            alpha=round(255*y/45)
            draw.line((0,y,575,y),fill=alpha)
            draw.line((0,739-y,575,739-y),fill=alpha)
        bg.paste(wide,(0,142),mask)
        frame=bg
    else:
        frame=ImageOps.fit(cell,(576,1024),centering=(.5,.49),method=Image.Resampling.LANCZOS)
    beat=index//2+1
    suffix="-cutaway" if index%2 else ""
    frame.save(a/f"{beat:02}{suffix}.jpg",format="JPEG",quality=95)
    print(f"SCENE_ART_READY {beat}{suffix}",flush=True)
import hashlib
assert len({hashlib.sha256(x.read_bytes()).hexdigest() for x in a.glob("*.jpg")})==2*len(b["beats"])
out=Path("new-short-output")
video=s.render(b,out,a,"Twelve original image-model illustrations from the continuity sheet",voice_model="google")
import subprocess
subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(video),"-f","null","-"],check=True)
report_path=out/"report.json"
report=json.loads(report_path.read_text())
assert report["publish_allowed"] is False and 30<=report["duration"]<=60 and report["visual_shots"]==12
report["method"]="12 original model illustrations; fast opening match cut, animated camera, warm Google narration, and burned captions"
report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(f"DRAFT_RENDERED_FOR_REVIEW {lang} {b['id']}",flush=True)
