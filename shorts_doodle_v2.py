"""V2 only: source-locked bilingual doodles, safe model-directed vector animation."""
import json, math, os, subprocess, re
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from gemini_fallback import ProviderUnavailable
import shorts_bilingual as b
import shorts_doodle_rig as rig
OUT=b.OUT
MODEL='jailbreak/claude-sonnet-4-6'
RULES="""You direct a colorful ORIGINAL 2D slapstick CARTOON, not a teacher.
The characters act out absurd events with expressive eyes, gestures, panic, and
visual jokes. One running gag and a real physical payoff. No physics diagrams,
educational facts, timelines, lessons, graphs, logos or copied movie characters.
Use a consistent silhouette and props, move characters and objects separately.
Keep Hindi/English scene meaning aligned, readable captions in safe area.
Original cartoon actors, clean rounded shapes and strong comedic posing.
Return JSON following the renderer's supported path and character schema."""

def validate(scene):
    for lang in ("en","hi"):
        title=scene["title_"+lang]
        if not isinstance(title,str) or not 2<=len(title.split())<=5 or len(title)>65 or any(ord(c)<32 for c in title): raise ValueError("title")
    if not re.search(r"[\u0900-\u097f]",scene["title_hi"]): raise ValueError("Hindi title")
    if scene.get("character") is not None: rig.validate(scene["character"])
    paths=scene["paths"]
    if not 10<=len(paths)<=32: raise ValueError("path count")
    groups={}
    for p in paths:
        pts=p["points"]; kind=p.get("kind","line")
        if kind not in ("line","polygon","ellipse") or not (3 if kind=="polygon" else 2)<=len(pts)<=80 or (kind=="ellipse" and len(pts)!=2): raise ValueError("shape")
        if any(len(q)!=2 or any(type(v) not in (int,float) or not .08<=v<=.92 for v in q) for q in pts): raise ValueError("points")
        if max(max(q[j] for q in pts)-min(q[j] for q in pts) for j in (0,1))<.025: raise ValueError("invisible shape")
        if kind=="ellipse" and any(pts[0][j]>=pts[1][j] for j in (0,1)): raise ValueError("ellipse corners")
        group=p["group"]
        if type(group)!=int or not 0<=group<=12: raise ValueError("group")
        dx,dy=p.get("dx",0),p.get("dy",0)
        if any(type(v) not in (int,float) or not -.18<=v<=.18 for v in (dx,dy)): raise ValueError("motion")
        if group in groups and groups[group]!=(dx,dy): raise ValueError("incoherent group motion")
        groups[group]=(dx,dy)
        delay=p.get("delay",0)
        if type(delay) not in (int,float) or not 0<=delay<=.35: raise ValueError("delay")
        if type(p.get("accent",False))!=bool: raise ValueError("accent")
    if len({v for v in groups.values() if v!=(0,0)})<2: raise ValueError("independent motion required")
def decode_object(raw):
    """Extract one complete JSON object, even with prose or Markdown around it."""
    if not isinstance(raw,str): raise ValueError("response content not text")
    decoder=json.JSONDecoder()
    for match in re.finditer(r"\{",raw):
        try:
            data,_=decoder.raw_decode(raw[match.start():])
        except ValueError:
            continue
        if isinstance(data,dict):
            return data
    raise ValueError("no complete JSON object")

def ask(prompt, model=MODEL):
    """V2 scene director: Claude first, independent Google Gemini on failures."""
    import requests, time
    from urllib.parse import urlparse
    from gemini_fallback import generate_json, gemini_configured, DEFAULT_MODEL

    if model != MODEL:
        raise ValueError("V2 primary model is fixed for repeatability")
    token = os.getenv("MODEL_API_KEY", "").strip()
    base = os.getenv("MODEL_BASE_URL", "").rstrip("/")
    last = "WusRouter is not configured"
    if token and urlparse(base).scheme == "https":
        for attempt in range(2):
            try:
                reply = requests.post(
                    base + "/chat/completions",
                    headers={"Authorization": "Bearer " + token},
                    json={"model": MODEL,
                          "messages": [{"role": "user", "content": prompt}],
                          "max_tokens": 8000},
                    timeout=(10, 120),
                )
                reply.raise_for_status()
                choice = reply.json()["choices"][0]
                if choice.get("finish_reason") == "length":
                    raise ValueError("truncated")
                raw = choice["message"]["content"]
                if isinstance(raw, list):
                    raw = "".join(x.get("text", "") for x in raw if isinstance(x, dict) and x.get("type") == "text")
                result = decode_object(raw)
                ask.last_model = MODEL
                return result
            except (requests.RequestException, ValueError, KeyError, TypeError, IndexError) as exc:
                status = getattr(getattr(exc, "response", None), "status_code", None)
                last = f"Claude request {type(exc).__name__}" + (f" HTTP {status}" if status else "")
                print("V2 primary director failed:", last, flush=True)
                if status in (401, 402, 403, 429):
                    break
                if attempt == 0:
                    time.sleep(2)
    if gemini_configured():
        result = generate_json(
            "Direct one concrete original animated 2D cartoon gag. "
            "Obey the strict geometry schema. Output only JSON, no prose.",
            prompt,
            max_output_tokens=8192,
        )
        ask.last_model = os.getenv("GEMINI_MODEL", DEFAULT_MODEL)
        return result
    from gemini_fallback import ProviderUnavailable
    raise ProviderUnavailable(last + "; add GEMINI_API_KEY in Actions Secrets to activate Google fallback")

COMPACT="""Draw ONE funny original CARTOON ACTION in JSON only.
Return {"groups":[{"move":[0,0],"shapes":[["l",0,[20,20,40,40]],["e",1,[40,40,60,60]]]}],"character":null}.
Groups share motion. move = dx,dy in integer percent -15..15.
Shapes are [kind,accent,flattened coordinates 8..92]. Each shape must span
at least 3 units. Kinds: l = line with 2+ points, p = polygon with 3+ points,
e = ellipse with two bounding corners. Use 14-24 total shapes in 3-6
groups. At least two independently moving groups in DIFFERENT directions.
Render recognizable cartoon props and ORIGINAL expressive characters.
One moving prop collides with, escapes or surprises another character.
Physically funny slapstick rather than arrows, science charts or diagrams.
Use an oversize acting face, sweat drops, comic impact lines and clear
staging; scene must have a visible GAG and REACTION. The plot is FICTION.
Make the scene look like a lively rounded-shape 2D cartoon, not a lecture.
Optional character {"side":"left","pose":"surprise","end_pose":"walk",
"expression":"surprised"}. Poses: explain, point_left, point_right, think,
surprise, walk, celebrate, idle; expressions: neutral, happy, curious,
surprised. Force character presence when physical joke requires acting.
Keep the bottom safe for captions. Never request raster images or 3D.
No title fields, prose or extra keys. Complete compact JSON object."""

def expand(raw,en,hi):
    paths=[]
    groups=raw["groups"]
    if not isinstance(groups,list) or not 3<=len(groups)<=6: raise ValueError("expected 3-6 groups")
    for i,g in enumerate(groups):
        dx,dy=g["move"]
        if any(type(v)!=int or not -15<=v<=15 for v in (dx,dy)): raise ValueError("group movement")
        for kind,accent,coords in g["shapes"]:
            if kind not in ("l","p","e") or type(accent)!=int or accent not in (0,1): raise ValueError("shape kind/accent")
            if len(coords)%2 or any(type(v) not in (int,float) or not math.isfinite(v) or not 8<=v<=92 for v in coords): raise ValueError("coordinate format")
            pts=[[coords[j]/100,coords[j+1]/100] for j in range(0,len(coords),2)]
            # Tiny decorative specks are not meaningful shapes; omit them, retaining
            # the full scene validator (minimum ten visible paths and independent motion).
            if len(pts)<2 or max(max(q[j] for q in pts)-min(q[j] for q in pts) for j in (0,1))<.025: continue
            paths.append({"kind":{"l":"line","p":"polygon","e":"ellipse"}[kind],"accent":bool(accent),
                          "points":pts,"group":i,"dx":dx/100,"dy":dy/100,"delay":min(.25,i*.04)})
    # Exact source words, no additional generative constraint on the model.
    def heading(beat): return " ".join(beat["narration"].split()[:4]).strip(".,!?।")
    scene={"title_en":heading(en),"title_hi":heading(hi),"paths":paths}
    if raw.get("character") is not None: scene["character"]=raw["character"]
    validate(scene)
    return scene

def direct(en,hi,bible,previous):
    payload={"english":en,"hindi":hi,"visual_bible":bible,"previous_scene":previous}
    feedback=""
    for attempt in range(6):
        try:
            raw=ask(COMPACT+"\n"+json.dumps(payload,ensure_ascii=False)+feedback)
            scene=expand(raw,en,hi)
            director_model=getattr(ask,"last_model",MODEL)
            print("Director success:",director_model,"attempt",attempt+1,flush=True)
            return scene,director_model
        except ProviderUnavailable:
            raise  # Stop immediately: Gemini key/quota cannot be fixed by redrawing
        except (RuntimeError,ValueError,KeyError,TypeError,IndexError) as e:
            feedback="\nPrevious attempt rejected: "+str(e)[:150]+". Return a corrected complete object."
            print("Claude scene rejected:",attempt+1,type(e).__name__,str(e)[:150],flush=True)
    raise RuntimeError("Claude could not produce a valid scene; no slideshow fallback")
def clamp(v): return max(0,min(1,v))
@lru_cache(maxsize=128)
def font(lang,size):
    family="Noto Sans Devanagari" if lang=="hi" else "DejaVu Sans"
    path=subprocess.check_output(["fc-match","-f","%{file}",family],text=True)
    return ImageFont.truetype(path,size)
def frame(scene,t,duration,lang):
    im=Image.new("RGB",(720,1280),"#e7f5f4"); d=ImageDraw.Draw(im)
    # Living hand-drawn cartoon backdrop with warm ground and gently drifting clouds.
    d.rectangle((0,940,720,1280),fill="#ffe2bd")
    d.line(((0,941),(720,941)),fill="#a37b80",width=7)
    for i in range(3):
        x=(100+i*270+int(t*13))%870-75
        y=95+(i%2)*65
        d.ellipse((x-55,y-12,x+57,y+26),fill="#fffdf5")
        d.ellipse((x-20,y-36,x+33,y+17),fill="#fffdf5")
    for i in range(10):
        x=(i*93+int(t*9))%820-50
        y=1010+(i%2)*88
        d.line(((x,y),(x+31,y-6)),fill="#d4ab99",width=4)
    # Typography uses a decaying spring entrance, then a readable hold.
    u=clamp(t/.65); spring=1-math.exp(-6*u)*math.cos(10*u)
    title=scene["title_"+lang]
    size=56
    while size>38 and d.textlength(title,font=font(lang,size))>620: size-=2
    d.text((360,160+round(28*(1-spring))),title,font=font(lang,size),fill="#20303a",anchor="mm")
    d.line([(80,210),(80+round(560*clamp(t/.7)),210)],fill="#df6337",width=5)
    for i,p in enumerate(scene["paths"]):
        start=min(duration*.40,p.get("delay",0)*duration+i*.045)
        u=clamp((t-start)/max(.35,min(1.15,duration*.30)))
        if u<=0: continue
        ease=1-(1-u)**3; pts=p["points"]; kind=p.get("kind","line")
        motion=1-(1-clamp((t-duration*.22)/max(.35,duration*.40)))**3
        xy=[(round(65+590*(x+p.get("dx",0)*motion)),round(260+650*(y+p.get("dy",0)*motion))) for x,y in pts]
        color="#da582e" if p.get("accent") else "#20303a"
        if kind=="ellipse":
            x0,y0=xy[0];x1,y1=xy[1]
            d.arc((x0,y0,x1,y1),0,360*ease,fill=color,width=9)
            if u>=.95:
                d.ellipse((x0,y0,x1,y1),
                          fill="#ffcf99" if p.get("accent") else "#b8dfeb",
                          outline=color,width=8)
        else:
            if kind=="polygon": xy.append(xy[0])
            lengths=[math.dist(a,c) for a,c in zip(xy,xy[1:])]
            left=sum(lengths)*ease; q=[xy[0]]
            for a,c,length in zip(xy,xy[1:],lengths):
                if left>=length: q.append(c);left-=length
                elif length:
                    q.append(tuple(round(a[j]+(c[j]-a[j])*left/length) for j in (0,1)));break
            if kind=="polygon" and u>=1:
                d.polygon(xy,fill="#f5c3a9" if p.get("accent") else "#dbe3df")
                d.line(xy,fill=color,width=8,joint="curve")
            elif len(q)>1: d.line(q,fill=color,width=9,joint="curve")
    if scene.get('character') is not None:
        rig.draw(d,scene['character'],t,duration)
        if t > duration*.48:
            pulse=8*math.sin(t*7)
            d.rounded_rectangle((527,548-pulse,656,624-pulse),
                                radius=21,fill="#fff0a6",outline="#bd5e68",width=5)
            d.text((589,586-pulse),"?!",fill="#683b6b",
                   font=font("en",46),anchor="mm")
    return im
def render(scene,seconds,path,lang):
    validate(scene);frames=round(seconds*24)
    if frames<24: raise ValueError("shot too short")
    cmd=["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s","720x1280","-r","24","-i","-","-an","-c:v","libx264","-preset","fast","-pix_fmt","yuv420p",str(path)]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        for i in range(frames): proc.stdin.write(frame(scene,i/24,seconds,lang).tobytes())
    finally:
        proc.stdin.close()
        if proc.wait()!=0: raise RuntimeError("render failed")
    b.motion_check(path)
def sample():
    paths=[]
    for i in range(10):
        group=i%3; x=.12+(i%3)*.25; y=.12+(i//3)*.17
        paths.append({"kind":"polygon" if i%2 else "ellipse","points": [[x,y],[x+.19,y+.12],[x,y+.12]] if i%2 else [[x,y],[x+.19,y+.12]],"accent":i%3==0,"group":group,"dx":.10 if group==0 else -.08 if group==1 else 0,"dy":0})
    return {"title_en":"Objects move","title_hi":"वस्तुएँ चलती हैं","paths":paths,"character":{"side":"left","pose":"think","end_pose":"point_right","expression":"curious"}}
def smoke():
    scene=sample();validate(scene)
    assert frame(scene,0,4,"en").tobytes()!=frame(scene,2,4,"en").tobytes()
    OUT.mkdir(exist_ok=True)
    render(scene,4,OUT/"doodle_smoke.mp4","hi")
    bad={**scene,"paths":scene["paths"][:1]}
    try: validate(bad)
    except ValueError: pass
    else: raise AssertionError("invalid plan accepted")
def image_first_main():
    """Same tutorial's still-image method, preserving V2's Drive/upload contract."""
    import shorts_stages as stages
    from reference_video import render_still_assets,verify_scene_assets,ken_burns
    from PIL import Image, ImageOps
    brief,scripts=stages.checked_plan()
    timelines=stages.timeline()
    english=scripts["en"]["beats"]
    if len(english)!=len(scripts["hi"]["beats"]):
        raise ValueError("Bilingual visual beat count mismatch")
    scene_images=render_still_assets(
        english,OUT,orientation="portrait",locked_style=brief.get("style_lock"))
    verified=verify_scene_assets(OUT)
    for lang in ("en","hi"):
        paths={}
        for i,source in enumerate(scene_images):
            dest=OUT/f"doodle_{lang}_{i}.mp4"
            ken_burns(source,dest,float(timelines[lang][i])+.15,
                      orientation="portrait",direction=1 if i%2==0 else -1)
            paths[str(i)]=str(dest)
        b.save(f"motion_paths_{lang}.json",paths)
        with Image.open(scene_images[0]) as img:
            ImageOps.fit(img.convert("RGB"),(720,1280)).save(
                OUT/f"thumbnail_{lang}.jpg",quality=93)
    storyboard=json.loads((OUT/"scene_prompts.json").read_text(encoding="utf-8"))
    b.save("doodle_plan.json",{
        "scenes":storyboard["shots"],
        "models":["gemini-2.5-flash-image"]*len(english),
        "source":"reference-image-first",
        "style_lock_sha256":verified["style_lock_sha256"],
    })
    b.edit_stage(scripts,timelines)
    b.quality_stage(timelines)
    from shorts_doodle_review import review
    review(OUT,timelines)
    report=stages.read("short_report.json")
    report.update(motion="reference-locked illustration stills with edited camera pan and zoom",
                  director_models=["gemini-2.5-flash-image"]*len(english),
                  scene_assets_verified=True,
                  visual_style_lock_sha256=verified["style_lock_sha256"],
                  human_visual_review_required=True)
    b.save("short_report.json",report)

def main():
    if os.getenv("IMAGE_FIRST_MODE","false").lower()=="true":
        return image_first_main()
    import shorts_stages as s
    scripts=s.data(); timelines=s.timeline()
    en=scripts["en"]["beats"];hi=scripts["hi"]["beats"]
    if len(en)!=len(hi): raise ValueError("Bilingual beat mismatch")
    plans=[];models=[]
    for i,(a,c) in enumerate(zip(en,hi)):
        scene,model=direct(a,c,scripts["en"]["visual_bible"],en[i-1]["action"] if i else "")
        plans.append(scene);models.append(model)
        b.save("doodle_plan.json",{"scenes":plans,"models":models})
    for lang in ("hi","en"):
        paths={}
        for i,scene in enumerate(plans):
            path=OUT/f"doodle_{lang}_{i}.mp4"
            render(scene,timelines[lang][i],path,lang)
            paths[str(i)]=str(path)
        b.save("motion_paths_"+lang+".json",paths)
        frame(plans[0],timelines[lang][0]*.8,timelines[lang][0],lang).save(OUT/f"thumbnail_{lang}.jpg")
    b.edit_stage(scripts,timelines)
    b.quality_stage(timelines)
    from shorts_doodle_review import review
    review(OUT, timelines)
    report=s.read("short_report.json")
    report.update(motion="procedural vector strokes, grouped movement and kinetic titles",director_models=models,human_visual_review_required=True,character_scenes=sum(bool(x.get("character")) for x in plans),publication="experimental artifact only")
    b.save("short_report.json",report)
if __name__=="__main__":
    import sys
    smoke() if "--smoke" in sys.argv else main()
