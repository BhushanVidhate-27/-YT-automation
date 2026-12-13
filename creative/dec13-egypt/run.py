"""Run a private, source-locked long episode through the existing documentary stack."""
import hashlib, io, json, math, os, re, subprocess, time
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps, ImageStat
import soundfile as sf
import documentary_v2 as d
import shorts_google_voice as g
import captioning
import shot_density
from gemini_fallback import generate_json

ROOT=Path("creative/dec13-egypt")
OUT=d.OUT
BRIEF=ROOT/"brief.json"
STYLE=("Cinematic archaeology documentary illustration: tactile near-photographic objects with carefully art-directed color, 16:9 horizontal. "
       "Deep shadows, motivated amber oil-lamp or sun light, soft cool shadow fill, physically plausible dust and stone grain, elegant compositions with one main subject. "
       "Favor clearly visible small details and varied macro, floor-level, high-angle and wide shots. "
       "No modern equipment in ancient settings, no logos, no captions, no legible invented inscriptions. Historical scenes are illustrated reconstructions.")
ORIGINAL_NORMALIZE=g.normalize
LAST_NEW_TAKE=0.0

def norm(s):
    s=re.sub(r"\b40\b","forty",s,flags=re.I)
    s=re.sub(r"\b(?:Seba|Seiba|Siba)\b","Seba",s,flags=re.I)
    return ORIGINAL_NORMALIZE(s)

def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def write(path,data):
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2))
    tmp.replace(path)

def split(pcm,lines,response):
    if response.get("extra_speech") is not False or norm(response.get("transcript",""))!=norm(" ".join(lines)):
        raise ValueError("Narration transcript mismatch")
    rows=response.get("scenes")
    if not isinstance(rows,list) or len(rows)!=len(lines):
        raise ValueError("Incomplete scene timings")
    total=len(pcm)/g.RATE
    times=[]
    for idx,(row,line) in enumerate(zip(rows,lines)):
        a=float(row["start"]); b=float(row["end"])
        if row.get("id")!=idx or norm(row.get("heard",""))!=norm(line):
            raise ValueError(f"Narration scene words did not match in beat {idx+1}")
        if not (math.isfinite(a) and math.isfinite(b) and 0<=a<b<=total+.30):
            raise ValueError(f"Timestamp did not fit the recording in beat {idx+1}")
        b=min(b,total)
        if times and a<times[-1][1]-.12:
            raise ValueError("Overlapping narration")
        times.append((a,b))
    if times[0][0]>1.1 or total-times[-1][1]>1.9:
        raise ValueError("Unaccounted opening or trailing silence")
    step=g.RATE//24
    bounds=[0]
    for left,right in zip(times,times[1:]):
        mid=(left[1]+right[0])/2
        limits=range(max(1,math.ceil((mid-.34)*24)),min(len(pcm)//step,math.floor((mid+.34)*24))+1)
        def energy(k):
            i=k*step
            block=pcm[max(0,i-200):min(len(pcm),i+200)]
            return float(np.sqrt(np.mean(block**2))) if len(block) else 1
        k=min(limits,key=lambda q:energy(q)+.005*abs(q/24-mid))
        if energy(k)>.034:
            raise ValueError("No quiet pause at a scene boundary")
        bounds.append(k*step)
    part=np.pad(pcm,(0,(-len(pcm))%step))
    bounds.append(len(part))
    durations=[(b-a)/g.RATE for a,b in zip(bounds,bounds[1:])]
    if not all(4.0<=s<=25 for s in durations):
        raise ValueError("Scene pacing is outside review limits")
    return durations

def chapter(lines,i):
    global LAST_NEW_TAKE
    folder=OUT/"checkpoints"; folder.mkdir(exist_ok=True)
    wav=folder/f"chapter-{i:02}.wav"
    path=folder/f"chapter-{i:02}.json"
    lock=hashlib.sha256("\n".join(lines).encode()).hexdigest()
    if path.exists():
        evidence=json.loads(path.read_text())
        if evidence["script"]!=lock or evidence["voice"]!="Charon" or evidence["sha"]!=sha(wav):
            raise RuntimeError("Invalid saved narration checkpoint")
        pcm,sr=sf.read(wav,dtype="float32")
    else:
        if i not in (1,4,5):
            raise RuntimeError("Unchanged approved chapter missing; won't regenerate it")
        if LAST_NEW_TAKE:
            time.sleep(max(0,65-(time.monotonic()-LAST_NEW_TAKE)))
        LAST_NEW_TAKE=time.monotonic()
        pcm,model,voice=g.generate_full(lines,"en",chapter_min=32,chapter_max=85,raw_script=True)
        if voice!="Charon" or model!="gemini-3.8-flash-lite-tts":
            raise RuntimeError("Configured narration differs from approved Charon model")
        wav.write_bytes(g.wav_bytes(pcm))
        sr=g.RATE
        evidence={"script":lock,"sha":sha(wav),"voice":voice,"model":model}
        write(path,evidence)
    if sr!=g.RATE or pcm.ndim!=1:
        raise RuntimeError("Invalid saved narration format")
    if "seconds" not in evidence:
        for attempt in range(2):
            try:
                evidence["seconds"]=split(pcm,lines,g.measure(pcm,lines))
                write(path,evidence)
                break
            except (ValueError, KeyError, TypeError) as error:
                if attempt==1:
                    raise RuntimeError("Same-track narration review did not pass") from error
                print("Retiming the same saved chapter audio",i,str(error) if isinstance(error,ValueError) else type(error).__name__,flush=True)
    durations=evidence["seconds"]
    if len(durations)!=len(lines) or not all(4<=x<=25 for x in durations):
        raise RuntimeError("Saved chapter pacing invalid")
    pcm=np.pad(pcm,(0,(-len(pcm))%(g.RATE//24)))
    if abs(len(pcm)/g.RATE-sum(durations))>.01:
        raise RuntimeError("Saved chapter length mismatch")
    print("EGYPT_CHARON_CHAPTER_VERIFIED",i,round(sum(durations),2),flush=True)
    return pcm,durations

def contact(paths):
    grid=Image.new("RGB",(1080,math.ceil(len(paths)/5)*122),(19,19,19))
    for j,p in enumerate(paths):
        with Image.open(p) as im:
            tile=ImageOps.fit(im.convert("RGB"),(216,122))
        grid.paste(tile,((j%5)*216,(j//5)*122))
    grid.save(OUT/"egypt-contact.jpg",quality=86)

def image(i,row,version=0):
    essential=row["visual"]
    alternate=(" Give a simple, documentary-faithful composition; prioritize the one required subject over decoration." if version else "")
    p=d.image(essential+alternate,i+version*100,fallback=False)
    with Image.open(p) as im:
        dims=im.size
        if min(dims)<512 or max(ImageStat.Stat(im.convert("RGB").resize((48,48))).stddev)<10:
            raise RuntimeError(f"Scene {i+1} lacks sufficient image detail")
    return p

GATES=("subject","lighting","texture","clean")
def review(items,rows):
    assets=[]
    for i,p in items:
        b=io.BytesIO()
        with Image.open(p) as im:
            ImageOps.fit(im.convert("RGB"),(640,360)).save(b,format="JPEG",quality=86)
        assets.append(("image/jpeg",b.getvalue()))
    instructions=("Review these illustrations in order for an archaeology documentary. Each image is paired with the numbered brief. "
        "Return JSON {scenes:[{id:integer,subject:boolean,lighting:boolean,texture:boolean,clean:boolean}]}. "
        "subject: core object and angle are readable and not replaced by a different subject. lighting: motivated, legible contrast with clear focal point. "
        "texture: tactile and not flat or plastic-like. clean: no modern intrusions in ancient scenes, no legible made-up writing, text overlays, logos or anatomy errors. "
        "Count the original artifacts as illustrated reconstructions. Do not fail on minor composition differences.")
    ans=generate_json(instructions,json.dumps([{"id":i+1,"required":rows[i]["visual"]} for i,_ in items]),max_output_tokens=2800,reference_images=assets)
    rr=ans.get("scenes",[])
    if not isinstance(rr,list) or len(rr)!=len(items) or [x.get("id") for x in rr]!=[i+1 for i,_ in items]:
        raise RuntimeError("Visual review did not return one ordered result per scene")
    return rr

def pictures(rows):
    ledger=OUT/"checkpoints"/"approved-images.json"
    saved=json.loads(ledger.read_text()) if ledger.exists() else {}
    held=[]
    repairs=0
    for start in range(0,len(rows),4):
        batch=[]
        for i in range(start,min(start+4,len(rows))):
            key=str(i+1)
            if key in saved:
                row=saved[key]
                file=d.WORK/("image_%03d.jpg"%row["asset_index"])
                if row["asset_index"] not in (i,i+100) or row["sha"]!=sha(file) or not all(row.get(k) is True for k in GATES):
                    raise RuntimeError("Approved image checkpoint mismatch")
            else:
                batch.append((i,image(i,rows[i])))
        if not batch:
            continue
        scores=review(batch,rows)
        for (i,p),score in zip(batch,scores):
            idx=i
            if not all(score.get(k) is True for k in GATES):
                if repairs>=4:
                    held.append(i+1)
                    continue
                repairs+=1
                p=image(i,rows[i],1)
                score=review([(i,p)],rows)[0]
                idx=i+100
            if not all(score.get(k) is True for k in GATES):
                held.append(i+1)
                print("EGYPT_SCENE_HELD",i+1,[k for k in GATES if score.get(k) is not True],flush=True)
                continue
            saved[str(i+1)]={"asset_index":idx,"sha":sha(p),**{k:True for k in GATES}}
            write(ledger,saved)
            print("EGYPT_SCENE_APPROVED",i+1,flush=True)
    paths=[d.WORK/("image_%03d.jpg"%saved[str(i+1)]["asset_index"]) for i in range(len(rows)) if str(i+1) in saved]
    if paths:
        contact(paths)
    if held or len(paths)!=len(rows):
        raise RuntimeError("Holding final preview; visual-review scenes outstanding: "+str(held))
    if len({sha(p) for p in paths})!=len(rows):
        raise RuntimeError("Duplicate illustration detected")
    return paths

def main():
    if os.getenv("PUBLISH")!="false" or os.getenv("IMAGE_PROVIDER")!="cloudflare" or os.getenv("CF_OWNER_CONFIRMED_FREE_ONLY")!="true":
        raise RuntimeError("Only the approved private free workflow may render")
    cfg=json.loads(BRIEF.read_text())
    rows=cfg["rows"]
    if len(rows)!=20 or cfg["language"]!="en":
        raise RuntimeError("Unexpected locked editorial brief")
    d.standards.STYLE_BLOCK=STYLE
    lines=[r["narration"] for r in rows]
    lengths=[]
    pcm=[]
    for i,start in enumerate(range(0,len(lines),4),1):
        samples,times=chapter(lines[start:start+4],i)
        pcm.append(samples); lengths.extend(times)
    duration=sum(lengths)
    if not 230<=duration<=320:
        raise RuntimeError("Long narration runtime outside 230–320s")
    narration=OUT/"charon-narration.wav"
    narration.write_bytes(g.wav_bytes(np.concatenate(pcm)))
    cap=captioning.save_srt(lines,lengths,OUT/"captions_en.srt")
    captioning.validate_srt(cap,duration)
    saved=OUT/"checkpoints"/"approved-images.json"
    if not saved.is_file() or not set(map(str,range(1,13)))<=set(json.loads(saved.read_text())):
        raise RuntimeError("The twelve approved illustrations must be restored before rendering")
    paths=pictures(rows)
    edits=[{"camera":x["camera"],"transition":"cut","overlay_type":"none","overlay_text":"",
            "shot_type":"detail" if x["camera"]=="detail" else "illustration",
            "subject":x["visual"],"single_action":"cinematic reveal"} for x in rows]
    raw=d.render_language(paths,lengths,narration,"en",edits)
    movie=OUT/"Ancient-Egypt-Sick-Day-Preview.mp4"
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-y","-i",str(raw),"-i",str(cap),"-map","0:v:0","-map","0:a:0","-map","1:0","-c:v","copy","-c:a","copy","-c:s","mov_text","-metadata:s:s:0","language=eng","-movflags","+faststart",str(movie)],check=True)
    d.standards.validate_video(movie,duration)
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(movie),"-map","0:v:0","-map","0:a:0","-f","null","-"],check=True)
    _,segments,_=shot_density.long_timeline(paths,lengths,edits)
    record={"title":cfg["title"],"seconds":round(duration,2),"voice":"Charon","unique_illustrations":len(paths),
            "editorial_shots":len(segments),"sha256":sha(movie),"brief_sha256":sha(BRIEF),"published":False,"passed":True,
            "approved_images":json.loads((OUT/"checkpoints"/"approved-images.json").read_text())}
    write(OUT/"long-preview-receipt.json",record)
    print("EGYPT_LONG_PREVIEW_VERIFIED",round(duration,2),len(paths),flush=True)

if __name__=="__main__":
    main()
