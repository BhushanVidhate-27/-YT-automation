"""V2 only: source-locked bilingual doodles, safe model-directed vector animation."""
import json, math, os, subprocess, re
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import shorts_bilingual as b
import shorts_doodle_rig as rig
import shorts_doodle_mesh as mesh
OUT=b.OUT
MODEL='jailbreak/claude-sonnet-4-6'
BACKUP_MODELS=('gemini-direct','mercury-2.5','zai-org/glm-5.3-flash:free')
ACTIVE_MODEL=None
RULES="""You direct a vertical 720x1280 educational doodle explainer. Return only JSON.
Motion-design skill adaptations: one idea per scene; immediate specific hook, no logo;
2-5 word kinetic title, center-weighted safe area, one accent, stagger 40-80ms,
spring ease on emphasis, faster exit than entrance, hold meaningful reveal.
Visualize the causal mechanism with recognizable concrete objects and a consistent
character silhouette when useful, not abstract random lines. Use line, polygon,
ellipse, and curved-looking polylines. Build each object from several paths with
the same group, and move groups independently in a meaningful action (not camera zoom).
Use arrows to communicate direction; add a split reveal for contrasts, a chart only
if facts include real data, and depth only where structure benefits. No invented
numbers, fake UI, logos, or extraneous claims. Use a short exact phrase from each
language's supplied narration for headings. Leave the bottom area free for captions.
Schema: {"title_en":"2 to 5 words","title_hi":"2 to 5 words","paths":[
{"kind":"line","points":[[0.1,0.2],[0.4,0.6]],"accent":false,"group":0,
"dx":0,"dy":0,"delay":0}, ...]}.
Coordinates 0.08..0.92 normalized in drawing area. 10-32 paths.
kind line (2+ points), polygon (3+), ellipse (two bounding corners).
Group 0..12; members of same group have identical dx/dy; at least two
nonzero independently moving groups (different directions), dx/dy -0.18..0.18.
delay 0..0.35 fraction of scene; build meaningful foreground/background layers.
For each scene draw an actual recognizable representation of the narration.
Optional character object: {"side":"left","pose":"think","end_pose":"point_right","expression":"curious"}.
Use the reusable character when a human reaction, explanation, or demonstration helps.
Allowed poses: explain, point_left, point_right, think, surprise, walk, celebrate, idle.
Allowed expressions: neutral, happy, curious, surprised. side: left, center, right.
Leave the lower drawing area clear where the character stands. No 3D."""
def validate(scene):
    for lang in ("en","hi"):
        title=scene["title_"+lang]
        if not isinstance(title,str) or not 2<=len(title.split())<=5 or len(title)>65 or any(ord(c)<32 for c in title): raise ValueError("title")
    if not re.search(r"[\u0900-\u097f]",scene["title_hi"]): raise ValueError("Hindi title")
    if scene.get("character") is not None: rig.validate(scene["character"])
    mesh.validate(scene.get("objects3d",[]))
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

def _ask_one(prompt,model):
    if model=='gemini-direct':
        import requests
        key=os.getenv("GEMINI_API_KEY")
        if not key: raise RuntimeError("Gemini fallback key missing")
        for name in ("gemini-2.5-flash","gemini-3.6-flash"):
            try:
                response=requests.post("https://generativelanguage.googleapis.com/v1beta/models/"+name+":generateContent",
                    headers={"x-goog-api-key":key},
                    json={"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"responseMimeType":"application/json","maxOutputTokens":8192}},timeout=(10,120))
                response.raise_for_status()
                return decode_object("".join(p.get("text","") for p in response.json()["candidates"][0]["content"]["parts"] if not p.get("thought")))
            except (requests.RequestException,ValueError,KeyError,IndexError,TypeError) as exc:
                print("Gemini director failed:",name,type(exc).__name__,getattr(getattr(exc,"response",None),"status_code",None),flush=True)
        raise RuntimeError("Gemini director failed")
    import requests,time
    from urllib.parse import urlparse
    base=os.environ["MODEL_BASE_URL"].rstrip("/")
    if urlparse(base).scheme!="https": raise RuntimeError("Invalid model URL")
    for attempt in range(2):
        try:
            r=requests.post(base+"/chat/completions",headers={"Authorization":"Bearer "+os.environ["MODEL_API_KEY"]},
                json={"model":model,"messages":[{"role":"user","content":prompt}],"max_tokens":8000},timeout=(10,120))
            r.raise_for_status(); choice=r.json()["choices"][0]
            if choice.get("finish_reason")=="length": raise ValueError("truncated")
            raw=choice["message"]["content"]
            if isinstance(raw,list):
                raw="".join(x.get("text","") for x in raw if isinstance(x,dict) and x.get("type")=="text")
            return decode_object(raw)
        except (requests.RequestException,ValueError,KeyError,TypeError,IndexError) as e:
            detail=str(e) if isinstance(e,ValueError) else type(e).__name__
            print("Director request failed:",model,detail[:100],getattr(getattr(e,"response",None),"status_code",None),flush=True)
            if attempt==0: time.sleep(2)
    raise RuntimeError("Director request failed")

def ask(prompt,model=None):
    global ACTIVE_MODEL
    candidates=(model,) if model else tuple(dict.fromkeys((ACTIVE_MODEL,)+BACKUP_MODELS+(MODEL,)))
    for candidate in candidates:
        if not candidate: continue
        try:
            result=_ask_one(prompt,candidate)
            ACTIVE_MODEL=candidate
            return result
        except RuntimeError:
            continue
    raise RuntimeError("All configured director models failed")

COMPACT="""Create one recognizable educational doodle scene using JSON only.
Return {"groups":[{"move":[0,0],"shapes":[["l",0,[20,20,40,40]],["e",1,[40,40,60,60]]]}],"character":null}.
Groups share motion. move = dx,dy in integer percent -15..15.
Shapes are [kind, accent 0 or 1, flattened integer coordinates 8..92]. Every shape must span at least 3 coordinate units on one axis.
Kinds l=line with at least two points, p=polygon with at least three points,
e=ellipse exactly two corners (top-left then bottom-right).
Use 14 to 24 total shapes, 3 to 6 groups, at least two groups moving in
different directions. Draw concrete objects and causal arrows rather than
abstract lines. Keep objects in the center; never use raster images. Add optional objects3d for a spatial mechanism: [{"kind":"ellipsoid","center":[0,0,0],"scale":[0.28,0.19,0.19],"color":"orange","spin":[0.8,0.2],"move":[0.1,0,0]}]. Kinds sphere, ellipsoid, cube, cone, cylinder, ring. Colors ink, orange, blue, teal, sand. Center each -0.65..0.65, scale each .08.. .55, spin each -2..2 radians/sec, move each -.25.. .25. Max 4 objects. Use only meaningful 3D shapes, not decorative geometry. Reserve center space for meshes; draw arrows and context around them.
Optional character: {"side":"left","pose":"think","end_pose":"point_right","expression":"curious"}.
Pose choices: explain, point_left, point_right, think, surprise, walk, celebrate, idle.
Expression choices: neutral, happy, curious, surprised. side: left, center, right.
Leave lower drawing area clear for the character. Make the scene illustrate the
given facts, not invent facts. Use consistent character and color treatment.
No title fields or prose. Allowed keys groups, character, objects3d. Return a complete compact JSON object."""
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
    if raw.get("objects3d") is not None: scene["objects3d"]=raw["objects3d"]
    validate(scene)
    return scene

def direct(en,hi,bible,previous):
    payload={"english":en,"hindi":hi,"visual_bible":bible,"previous_scene":previous}
    cold_open=not previous
    feedback=""
    for attempt in range(6):
        try:
            raw=ask(COMPACT+("\nOPENING: design a recognizable subject already visible at frame zero, then a fast causal reveal; keep first-frame composition clear. Use 3D if meaningful." if cold_open else "")+"\n"+json.dumps(payload,ensure_ascii=False)+feedback)
            scene=expand(raw,en,hi)
            scene["cold_open"]=cold_open
            print("Director success:",ACTIVE_MODEL,"attempt",attempt+1,flush=True)
            return scene,ACTIVE_MODEL
        except (RuntimeError,ValueError,KeyError,TypeError,IndexError) as e:
            feedback="\nPrevious attempt rejected: "+str(e)[:150]+". Return a corrected complete object."
            print("Director scene rejected:",attempt+1,type(e).__name__,str(e)[:150],flush=True)
    raise RuntimeError("Director could not produce a valid scene; no slideshow fallback")
def clamp(v): return max(0,min(1,v))
@lru_cache(maxsize=128)
def font(lang,size):
    family="Noto Sans Devanagari" if lang=="hi" else "DejaVu Sans"
    path=subprocess.check_output(["fc-match","-f","%{file}",family],text=True)
    return ImageFont.truetype(path,size)
def frame(scene,t,duration,lang):
    im=Image.new("RGB",(720,1280),"#faf5e8"); d=ImageDraw.Draw(im)
    # Typography uses a decaying spring entrance, then a readable hold.
    u=clamp((t+(.25 if scene.get('cold_open') else 0))/.65); spring=1-math.exp(-6*u)*math.cos(10*u)
    title=scene["title_"+lang]
    size=56
    while size>38 and d.textlength(title,font=font(lang,size))>620: size-=2
    d.text((360,160+round(28*(1-spring))),title,font=font(lang,size),fill="#20303a",anchor="mm")
    d.line([(80,210),(80+round(560*clamp(t/.7)),210)],fill="#df6337",width=5)
    for i,p in enumerate(scene["paths"]):
        start=min(duration*.40,p.get("delay",0)*duration+i*.045)
        lead=.65 if scene.get('cold_open') and i<max(5,len(scene['paths'])//2) else 0
        u=clamp((t+lead-start)/max(.35,min(1.15,duration*.30)))
        if u<=0: continue
        ease=1-(1-u)**3; pts=p["points"]; kind=p.get("kind","line")
        onset=0 if scene.get('cold_open') else duration*.12
        motion=1-(1-clamp((t-onset)/max(.35,duration*.55)))**3
        xy=[(round(65+590*(x+p.get("dx",0)*motion)),round(260+650*(y+p.get("dy",0)*motion))) for x,y in pts]
        color="#da582e" if p.get("accent") else "#20303a"
        if kind=="ellipse":
            x0,y0=xy[0];x1,y1=xy[1]
            d.arc((x0,y0,x1,y1),0,360*ease,fill=color,width=9)
            if u>=1: d.ellipse((x0,y0,x1,y1),outline=color,width=9)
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
    if scene.get('objects3d'):
        mesh.draw(d,scene['objects3d'],t,duration)
    if scene.get('character') is not None:
        rig.draw(d,scene['character'],t,duration)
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
    scene=sample();scene["objects3d"]=[{"kind":"ellipsoid","center":[0,0,0],"scale":[.35,.19,.22],"color":"orange","spin":[1,.4],"move":[.1,0,0]}];scene["cold_open"]=True;validate(scene)
    assert frame(scene,0,4,"en").tobytes()!=frame(scene,2,4,"en").tobytes()
    OUT.mkdir(exist_ok=True)
    render(scene,4,OUT/"doodle_smoke.mp4","hi")
    bad={**scene,"paths":scene["paths"][:1]}
    try: validate(bad)
    except ValueError: pass
    else: raise AssertionError("invalid plan accepted")
def main():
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
    report.update(motion="hybrid perspective mesh animation, procedural vector strokes, grouped movement and kinetic titles",mesh_scenes=sum(bool(x.get("objects3d")) for x in plans),cold_open=True,director_models=models,human_visual_review_required=True,character_scenes=sum(bool(x.get("character")) for x in plans),publication="experimental artifact only")
    b.save("short_report.json",report)
if __name__=="__main__":
    import sys
    smoke() if "--smoke" in sys.argv else main()
