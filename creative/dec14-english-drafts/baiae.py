"""Build a source-locked, private Baiae Short using the existing production adapters."""
import hashlib, io, json, os, subprocess
from pathlib import Path
from PIL import Image, ImageOps
import soundfile as sf
from captioning import save_srt, validate_srt
from gemini_fallback import generate_json
import shorts_google_voice as voice
from shorts_caption_styles import write_styled_captions
from shorts_bilingual import encode_short_delivery
from shorts_production import make_keyframe, sound_mix, verify_final
from video_editor_agent import camera_filter

ROOT=Path("creative/dec14-english-drafts")
OUT=Path("short_output")
GATES=("subject","clean","legible")
BIBLE=("Illustrated Roman maritime archaeology documentary with tactile stone, a muted teal sea and golden Roman-era sunlight. "
       "Accurate Roman masonry and mosaic geometry, clear foreground, no gore, no text or logos. Keep the main action centered for 9:16.")
def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def review(items,rows):
    assets=[]
    for i,path in items:
        buf=io.BytesIO()
        with Image.open(path) as im:
            ImageOps.fit(im.convert("RGB"),(360,640)).save(buf,format="JPEG",quality=90)
        assets.append(("image/jpeg",buf.getvalue()))
    gate=("Inspect the corresponding ordered portrait illustrations for an archaeological Short. "
          "Return JSON {scenes:[{id:integer,subject:boolean,clean:boolean,legible:boolean}]}. "
          "Subject means actual requested place, objects and action, not a substitute. "
          "Clean means no misplaced modern props (modern dive gear allowed only in modern scenes), legible invented text, anatomy errors or misleading imagery. "
          "Legible means focal object clear at phone size. Do not fail a merely different color or composition.")
    answer=generate_json(gate,json.dumps([{"id":i,"request":rows[i]["visual"]} for i,_ in items]),max_output_tokens=2300,reference_images=assets)
    items2=answer.get("scenes",[])
    if [r.get("id") for r in items2]!=[i for i,_ in items]:
        raise RuntimeError("Incomplete ordered image review")
    return items2

def main():
    if any(os.getenv(k)!="false" for k in ("PUBLISH","SHORTS_PUBLIC_UPLOAD","MANUAL_PUBLIC_RELEASE","MANUAL_PRIVATE_TEST")):
        raise RuntimeError("This Short is artifact-only")
    if os.getenv("CF_OWNER_CONFIRMED_FREE_ONLY")!="true":
        raise RuntimeError("Free-only Cloudflare account required")
    OUT.mkdir(exist_ok=True)
    cfg=json.loads((ROOT/"baiae.json").read_text())
    rows=cfg["rows"]
    if cfg["language"]!="en" or len(rows)!=7:
        raise RuntimeError("Unexpected short brief")
    align=OUT/"voice_alignment_en.json"
    script_hash=hashlib.sha256("\n".join(r["narration"] for r in rows).encode()).hexdigest()
    if align.exists():
        report=json.loads(align.read_text())
        if report["script_sha256"]!=script_hash or report["narration_sha256"]!=sha(OUT/"narration_en.wav"):
            raise RuntimeError("Short narration checkpoint changed")
        lengths=[sf.info(OUT/f"en_{i}.wav").duration for i in range(len(rows))]
    else:
        lengths,report=voice.render(rows,"en",OUT)
    if report["voice"]!="Charon" or not 32<=sum(lengths)<=53:
        raise RuntimeError("Short narration has wrong voice or pacing")
    ledger=OUT/"approved.json"
    approved=json.loads(ledger.read_text()) if ledger.exists() else {}
    repairs=0
    for offset in range(0,len(rows),4):
        group=[]
        for i in range(offset,min(offset+4,len(rows))):
            k=str(i)
            if k in approved:
                p=OUT/approved[k]["name"]
                if sha(p)!=approved[k]["sha"] or not all(approved[k].get(x) is True for x in GATES):
                    raise RuntimeError("Approved Short shot changed")
                continue
            p=OUT/f"scene-{i}.jpg"
            if not p.exists():
                make_keyframe(rows[i]["visual"],BIBLE,p)
            group.append((i,p))
        if not group:
            continue
        for (i,p),score in zip(group,review(group,rows)):
            if not all(score.get(k) is True for k in GATES):
                if repairs>=2:
                    continue
                repairs+=1
                p=OUT/f"scene-{i}-repair.jpg"
                if not p.exists():
                    make_keyframe(rows[i]["visual"]+" Simplify to the exact main subject and leave its silhouette unobstructed.",BIBLE,p)
                score=review([(i,p)],rows)[0]
            if all(score.get(k) is True for k in GATES):
                approved[str(i)]={"name":p.name,"sha":sha(p),**{k:True for k in GATES}}
                ledger.write_text(json.dumps(approved,indent=2))
    if set(approved)!=set(map(str,range(len(rows)))) or len({r["sha"] for r in approved.values()})!=len(rows):
        raise RuntimeError("Baiae Short held by its visual review; preserve original art and audio")
    clips=[];durations=[]
    for i,r in enumerate(rows):
        path=OUT/f"fit-{i}.jpg"
        with Image.open(OUT/approved[str(i)]["name"]) as im:
            ImageOps.fit(im.convert("RGB"),(1440,2560)).save(path,quality=95)
        dest=OUT/f"clip-{i}.mp4"
        frames=round(lengths[i]*24)
        camera={"wide":"pull_out","reveal":"pan_right"}.get(r["camera"],r["camera"])
        vf=camera_filter(camera,frames,fps=24,size=(720,1280))+",setsar=1,format=yuv420p"
        subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-loop","1","-framerate","24","-i",str(path),"-vf",vf,
                        "-frames:v",str(frames),"-c:v","libx264","-preset","fast","-an",str(dest)],check=True)
        clips.append(dest)
        durations.append(frames/24)
    cap=OUT/"baiae.srt"; ass=OUT/"baiae.ass"
    save_srt([r["narration"] for r in rows],durations,cap)
    validate_srt(cap,sum(durations))
    write_styled_captions(cap,ass,lang="en",profile="auto",title=cfg["title"])
    mix=sound_mix(OUT,"en",rows)
    concat=OUT/"concat.txt"; concat.write_text("\n".join(f"file '{p.name}'" for p in clips))
    movie=OUT/"Baiae-English-Short.mp4"
    encode_short_delivery(concat,mix,cap,movie,styled_captions=ass)
    verify_final(movie,sum(durations))
    duration=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",str(movie)]))
    receipt={"title":cfg["title"],"seconds":duration,"voice":"Charon","language":"en",
             "unique_illustrations":len(rows),"sources":cfg["sources"],"passed":True,"published":False,"sha256":sha(movie)}
    (OUT/"private-receipt.json").write_text(json.dumps(receipt,indent=2))
    print("BAIAE_PRIVATE_VERIFIED",receipt["sha256"],duration,"Charon",len(rows),flush=True)

if __name__=="__main__":
    main()
