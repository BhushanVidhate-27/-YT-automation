"""Experimental deterministic doodle renderer. Model output is data, never executable code."""
import json, math, os, subprocess
from pathlib import Path
from PIL import Image, ImageDraw
import shorts_bilingual as b
from shorts_text import primary
OUT=b.OUT
RULES="""One idea per scene, hook in first second, one accent, 40-80ms stagger,
spring entrances, progressive stroke drawing, meaningful motion, hold important frames.
Explain the actual narration with recognizable objects and causal diagrams.
No invented statistics, no decorative generic icons, no raster backgrounds.
Return {"scenes":[{"paths":[{"points":[[x,y],...],"accent":false,"dx":0,"dy":0}]}]}.
Each scene corresponds exactly to one beat. Coordinates normalized 0..1 within central drawing area.
Use 8-40 polylines per scene, at least two independently moving paths (dx/dy -0.15..0.15).
Paths represent recognizable outlines, arrows, people and objects. No text in paths."""
def validate(scene):
    paths=scene["paths"]
    if not 8<=len(paths)<=40: raise ValueError("path count")
    moving=0
    for p in paths:
        pts=p["points"]
        if not 2<=len(pts)<=100 or any(len(q)!=2 or any(type(v) not in (int,float) or not 0<=v<=1 for v in q) for q in pts): raise ValueError("points")
        for k in ("dx","dy"):
            if type(p.get(k,0)) not in (int,float) or not -.15<=p.get(k,0)<=.15: raise ValueError("motion")
        moving+=bool(p.get("dx") or p.get("dy"))
    if moving<2: raise ValueError("independent motion required")
def direct(beats):
    for model in ("jailbreak/claude-sonnet-4-6","zai-org/glm-5.3-flash:free"):
        os.environ["MODEL_NAME"]=model
        try:
            scenes=primary(RULES+" Narration beats: "+json.dumps([x["narration"] for x in beats],ensure_ascii=False))["scenes"]
            if len(scenes)!=len(beats): raise ValueError("scene count")
            for scene in scenes: validate(scene)
            return scenes
        except (RuntimeError,ValueError,KeyError,TypeError) as e:
            print("Director failed:",model,type(e).__name__,flush=True)
    raise RuntimeError("No valid animation plan")
def frame(scene,t,duration):
    im=Image.new("RGB",(720,1280),"#f9f5e9")
    d=ImageDraw.Draw(im)
    for i,p in enumerate(scene["paths"]):
        u=max(0,min(1,(t-i*.055)/max(.25,min(1.3,duration*.35))))
        if u<=0: continue
        ease=1-(1-u)**3
        pts=p["points"]
        n=(len(pts)-1)*ease
        k=min(len(pts)-2,int(n))
        q=[*pts[:k+1],[pts[k][j]+(pts[k+1][j]-pts[k][j])*(n-k) for j in (0,1)]]
        motion=math.sin(math.pi*max(0,min(1,(t-.7)/max(.2,duration-1))))
        xy=[(round(80+560*(x+p.get("dx",0)*motion)),round(240+690*(y+p.get("dy",0)*motion))) for x,y in q]
        d.line(xy,fill="#d45b30" if p.get("accent") else "#202c35",width=7,joint="curve")
    return im
def render(scene,seconds,path):
    validate(scene)
    frames=round(seconds*24)
    if frames<24: raise ValueError("shot too short")
    cmd=["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s","720x1280","-r","24","-i","-","-an","-c:v","libx264","-preset","fast","-pix_fmt","yuv420p",str(path)]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        for i in range(frames): proc.stdin.write(frame(scene,i/24,seconds).tobytes())
    finally:
        proc.stdin.close()
        if proc.wait()!=0: raise RuntimeError("render failed")
def smoke():
    scene={"paths":[{"points":[[.2,.1+i*.08],[.7,.1+i*.08],[.8,.13+i*.08]],"dx":.05 if i<2 else 0} for i in range(8)]}
    assert frame(scene,0,3).tobytes()!=frame(scene,1.5,3).tobytes()
    OUT.mkdir(exist_ok=True)
    render(scene,3,OUT/"doodle_smoke.mp4")
def main():
    import shorts_stages as s
    scripts=s.data(); timelines=s.timeline()
    for lang in ("hi","en"):
        scenes=direct(scripts[lang]["beats"])
        b.save("doodle_plan_"+lang+".json",scenes)
        paths={}
        for i,scene in enumerate(scenes):
            path=OUT/f"doodle_{lang}_{i}.mp4"
            render(scene,timelines[lang][i],path)
            paths[str(i)]=str(path)
        b.save("motion_paths_"+lang+".json",paths)
    b.edit_stage(scripts,timelines)
    b.quality_stage(timelines)
    report=s.read("short_report.json")
    report["motion"]="procedural doodle strokes and independent path motion"
    b.save("short_report.json",report)
if __name__=="__main__":
    import sys
    smoke() if "--smoke" in sys.argv else main()
