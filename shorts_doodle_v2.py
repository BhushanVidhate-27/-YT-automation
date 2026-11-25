"""V2 only: source-locked bilingual doodles, safe model-directed vector animation."""
import json, math, os, subprocess, re
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import shorts_bilingual as b
import shorts_doodle_rig as rig
OUT=b.OUT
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
def ask(prompt,model):
    import requests,time
    from urllib.parse import urlparse
    from shorts_text import decode
    base=os.environ["MODEL_BASE_URL"].rstrip("/")
    if urlparse(base).scheme!="https": raise RuntimeError("Invalid model URL")
    for attempt in range(2):
        try:
            r=requests.post(base+"/chat/completions",headers={"Authorization":"Bearer "+os.environ["MODEL_API_KEY"]},
                json={"model":model,"messages":[{"role":"user","content":prompt}],"max_tokens":4500},timeout=(10,100))
            r.raise_for_status(); choice=r.json()["choices"][0]
            if choice.get("finish_reason")=="length": raise ValueError("truncated")
            return decode(choice["message"]["content"])
        except (requests.RequestException,ValueError,KeyError,TypeError,IndexError) as e:
            print("Director request failed",model,type(e).__name__,getattr(getattr(e,"response",None),"status_code",None),flush=True)
            if attempt==0: time.sleep(2)
    raise RuntimeError("Model request failed")
def direct(en,hi,bible,previous):
    payload={"english":en,"hindi":hi,"visual_bible":bible,"previous_scene":previous}
    for model in ("jailbreak/claude-sonnet-4-6","zai-org/glm-5.3-flash:free"):
        try:
            scene=ask(RULES+"\n"+json.dumps(payload,ensure_ascii=False),model)
            validate(scene)
            for lang,beat in (("en",en),("hi",hi)):
                norm=lambda s: re.sub(r"[^\w\s\u0900-\u097f]","",s.casefold()).split()
                if not set(norm(scene["title_"+lang])).issubset(set(norm(beat["narration"]))): raise ValueError("title not source locked")
            print("Director success:",model,flush=True)
            return scene,model
        except (RuntimeError,ValueError,KeyError,TypeError,IndexError) as e:
            print("Director rejected:",model,type(e).__name__,flush=True)
    raise RuntimeError("No valid animation plan; refusing slideshow fallback")
def clamp(v): return max(0,min(1,v))
@lru_cache(maxsize=128)
def font(lang,size):
    family="Noto Sans Devanagari" if lang=="hi" else "DejaVu Sans"
    path=subprocess.check_output(["fc-match","-f","%{file}",family],text=True)
    return ImageFont.truetype(path,size)
def frame(scene,t,duration,lang):
    im=Image.new("RGB",(720,1280),"#faf5e8"); d=ImageDraw.Draw(im)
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
    scene=sample();validate(scene)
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
    report.update(motion="procedural vector strokes, grouped movement and kinetic titles",director_models=models,human_visual_review_required=True,character_scenes=sum(bool(x.get("character")) for x in plans),publication="experimental artifact only")
    b.save("short_report.json",report)
if __name__=="__main__":
    import sys
    smoke() if "--smoke" in sys.argv else main()
