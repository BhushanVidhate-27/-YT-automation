from pathlib import Path
import hashlib,json,os,sys,time,subprocess
from PIL import Image,ImageOps,ImageFilter,ImageEnhance,ImageDraw

base=Path("creative/wooden-vending")
manifest=json.loads((base/"brief.json").read_text(encoding="utf-8"))
assert manifest["delivery"]=="artifacts-only"
assert not any(os.environ.get(k) for k in ("YOUTUBE_REFRESH_TOKEN","YOUTUBE_CLIENT_SECRET"))

# Keep the shared production renderer immutable. Adapt a run-local copy
# for the supplied time grid and let the existing Google/ASR checks run.
source_dir=Path("creative/new-shorts-dec05").resolve()
runtime=Path("wooden-preview-runtime").resolve()
runtime.mkdir(exist_ok=True)
src=(source_dir/"ancient_image_short.py").read_text(encoding="utf-8")
def change(old,new):
    global src
    if src.count(old)!=1:
        raise ValueError("Pinned preview renderer contract did not match")
    src=src.replace(old,new)
change('not 4<=len(beats)<=6:', 'not 4<=len(beats)<=8:')
change('frames=max(3*FPS,round(dur*FPS))\n        if frames>10*FPS:\n            raise ValueError(f"split narration beat {i} into simpler lines")',
       'endpoints=b["markers_s"]\n        frames=round(FPS*(endpoints[i]-endpoints[i-1]))\n        tempo=max(1.,duration/(frames/FPS-.14))\n        if tempo>1.45:\n            raise ValueError(f"Google voice exceeds the supplied time slot {i}")\n        voice_filter=f"atempo={tempo:.5f},apad" if tempo>1 else "apad"')
change('first=max(1,round(frames*.48)); second=frames-first',
       'first=frames-round(.72*FPS) if i==len(b["beats"]) else max(1,round(frames*(.72 if i==1 else .50))); second=frames-first')
change('"-af","apad","-t",f"{secs:.8f}"','"-af",voice_filter,"-t",f"{secs:.8f}"')
change('y="(ih-ih/zoom)*0.44" if reverse else "(ih-ih/zoom)*0.55"',
       'y=f"(ih-ih/zoom)*(0.25+0.5*on/{n})" if i==2 else ("(ih-ih/zoom)*0.44" if reverse else "(ih-ih/zoom)*0.55")')
line=next(x for x in src.splitlines() if x.strip().startswith("spoken=re.sub"))
change(line,"        import textwrap\n        spoken=textwrap.fill(row['narration'],width=32,break_long_words=False)")
(runtime/"ancient_image_short.py").write_text(src,encoding="utf-8")
compile(src,str(runtime/"ancient_image_short.py"),"exec")
sys.path[:0]=[str(runtime),str(source_dir)]
import ancient_image_short as s
import shorts_google_voice as g

b=s.brief(manifest["brief"])
b["markers_s"]=manifest["markers_s"]
assert b["markers_s"]==[0,4,11,19,27,35,46,52,60]
base_generate=g.generate_full
def directed(lines,lang,**kw):
    kw["performance"]="Clear casual storyteller. Moderately brisk but not rushed. Read only the supplied narration verbatim, warm and precise, with natural pauses at periods. Do not read section headings or add any words."
    return base_generate(lines,lang,**kw)
g.generate_full=directed
base_measure=g.measure
def measured(samples,lines):
    for retry in range(3):
        try:
            return base_measure(samples,lines)
        except g.VoiceUnavailable as ex:
            if retry==2 or not any(str(ex).endswith(str(n)) for n in (500,502,503,504)):
                raise
            time.sleep(4*(retry+1))
g.measure=measured

sheet=s.graphic((base/"storyboard.png").read_bytes())
w,h=sheet.size
if abs(w/3-h/4)>5:
    raise ValueError(f"Invalid storyboard grid: {sheet.size}")
art=Path("wooden-art")
art.mkdir()
pairs=[(0,1),(1,1),(2,3),(4,5),(6,7),(8,9),(10,11),(11,0)]
for i,pair in enumerate(pairs,1):
    for j,n in enumerate(pair):
        row,col=divmod(n,3)
        cell=sheet.crop((round(w*col/3)+2,round(h*row/4)+2,round(w*(col+1)/3)-2,round(h*(row+1)/4)-2))
        if n in {0,2,4,5,7,8,9,11}:
            bg=ImageOps.fit(cell,(576,1024)).filter(ImageFilter.GaussianBlur(43))
            bg=ImageEnhance.Brightness(bg).enhance(.67)
            wide=ImageOps.fit(cell,(576,700),method=Image.Resampling.LANCZOS)
            mask=Image.new("L",wide.size,255)
            draw=ImageDraw.Draw(mask)
            for y in range(45):
                draw.line((0,y,575,y),fill=round(255*y/44))
                draw.line((0,699-y,575,699-y),fill=round(255*y/44))
            bg.paste(wide,(0,162),mask)
            frame=bg
        else:
            frame=ImageOps.fit(cell,(576,1024),centering=(.5,.46 if j else .54),method=Image.Resampling.LANCZOS)
        frame.save(art/f"{i:02}{'-cutaway' if j else ''}.jpg",quality=95)
out=Path("wooden-preview-output")
video=s.render(b,out,art,"Twelve original generated illustrations; deliberate re-use for the visual loop",voice_model="google")
subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(video),"-f","null","-"],check=True)
p=out/"report.json"
report=json.loads(p.read_text())
assert report["publish_allowed"] is False and 59.9<=report["duration"]<=60.2
assert [x["start_ms"] for x in report["beats"]]==[i*1000 for i in b["markers_s"][:-1]]
report.update({"narration_script":[x["narration"] for x in b["beats"]],"editorial_status":manifest["claim_status"],"method":"Eight timed beats, twelve original shots with cutaways, intentional opening/closing loop"})
p.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print("WOODEN_PREVIEW_VALIDATED",report["duration"],flush=True)
