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

ROOT=Path("creative/dec14-qutb-hindi")
OUT=d.OUT
BRIEF=ROOT/"brief.json"
STYLE=("Cinematic archaeology documentary illustration: tactile near-photographic objects with carefully art-directed color, 16:9 horizontal. "
       "Deep shadows, motivated amber oil-lamp or sun light, soft cool shadow fill, physically plausible dust and stone grain, elegant compositions with one main subject. "
       "Favor clearly visible small details and varied macro, floor-level, high-angle and wide shots. "
       "No modern equipment in ancient settings, no logos, no captions, no legible invented inscriptions. Historical scenes are illustrated reconstructions.")
ORIGINAL_NORMALIZE=g.normalize
LAST_NEW_TAKE=0.0

def norm(s):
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
    if not all(4.0<=s<=32 for s in durations):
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
        if evidence["script"]!=lock or evidence["voice"]!="Kore" or evidence["sha"]!=sha(wav):
            raise RuntimeError("Invalid saved narration checkpoint")
        pcm,sr=sf.read(wav,dtype="float32")
    else:
        raise RuntimeError("Saved Hindi narration required; no new voice generation in this run")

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
    if len(durations)!=len(lines) or not all(4<=x<=32 for x in durations):
        raise RuntimeError("Saved chapter pacing invalid")
    pcm=np.pad(pcm,(0,(-len(pcm))%(g.RATE//24)))
    if abs(len(pcm)/g.RATE-sum(durations))>.01:
        raise RuntimeError("Saved chapter length mismatch")
    print("QUTB_KORE_CHAPTER_VERIFIED",i,round(sum(durations),2),flush=True)
    return pcm,durations

def contact(paths):
    grid=Image.new("RGB",(1080,math.ceil(len(paths)/5)*122),(19,19,19))
    for j,p in enumerate(paths):
        with Image.open(p) as im:
            tile=ImageOps.fit(im.convert("RGB"),(216,122))
        grid.paste(tile,((j%5)*216,(j//5)*122))
    grid.save(OUT/"qutb-contact.jpg",quality=86)

def image(i,row,version=0):
    raise RuntimeError("New illustration generation disabled by owner")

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
                print("QUTB_SCENE_HELD",i+1,[k for k in GATES if score.get(k) is not True],flush=True)
                continue
            saved[str(i+1)]={"asset_index":idx,"sha":sha(p),**{k:True for k in GATES}}
            write(ledger,saved)
            print("QUTB_SCENE_APPROVED",i+1,flush=True)
    paths=[d.WORK/("image_%03d.jpg"%saved[str(i+1)]["asset_index"]) for i in range(len(rows)) if str(i+1) in saved]
    if paths:
        contact(paths)
    if held or len(paths)!=len(rows):
        raise RuntimeError("Holding final preview; visual-review scenes outstanding: "+str(held))
    if len({sha(p) for p in paths})!=len(rows):
        raise RuntimeError("Duplicate illustration detected")
    return paths

def salvage_existing_scene(rows):
    ledger=OUT/"checkpoints"/"approved-images.json"
    saved=json.loads(ledger.read_text())
    expected=set(range(1,21))-{7}
    if set(map(int,saved))!=expected:
        raise RuntimeError("Expected the exact 19 accepted scenes, with only scene seven held")
    slots=[d.WORK/"image_006.jpg",d.WORK/"image_106.jpg",
           OUT/"old_candidates"/"image_006.jpg",OUT/"old_candidates"/"image_106.jpg"]
    scratch=OUT/"existing_scene_review"; scratch.mkdir(exist_ok=True)
    candidate_paths=[]
    for original in slots:
        if not original.is_file():
            continue
        with Image.open(original) as image:
            im=image.convert("RGB")
        w,h=im.size
        # Review just the saved image and tighter crops of that same image.
        for region in ((0,0,1,1),(.12,.12,.88,.88),(.08,.28,.92,.96),(.23,.08,.94,.92)):
            box=tuple(round(k*n) for k,n in zip(region,(w,h,w,h)))
            sample=im.crop(box)
            if min(sample.size)<512:
                continue
            p=scratch/f"candidate-{len(candidate_paths)+1:02}.jpg"
            sample.save(p,quality=95)
            candidate_paths.append(p)
    if not candidate_paths:
        raise RuntimeError("No existing shots for scene seven were present")
    visual_rows=rows.copy()
    visual_rows[6]={**rows[6],"visual":"Legible close-up of a sandstone block, chiselled stone, or a historian inspecting the stone. Must visually support the narration about separating evidence from speculative machinery. No legible invented writing, prominent diagram, lifting device, modern brand, or malformed prominent anatomy."}
    for p in candidate_paths:
        result=review([(6,p)],visual_rows)[0]
        print("QUTB_EXISTING_CANDIDATE",p.name,[k for k in GATES if result.get(k) is not True],flush=True)
        if all(result.get(k) is True for k in GATES):
            final=d.WORK/"image_106.jpg"
            final.write_bytes(p.read_bytes())
            saved["7"]={"asset_index":106,"sha":sha(final),**{k:True for k in GATES}}
            write(ledger,saved)
            print("QUTB_EXISTING_SCENE_APPROVED",7,p.name,flush=True)
            return
    raise RuntimeError("No existing scene seven shot or crop passed visual review; no images generated")

def main():
    if os.getenv("PUBLISH")!="false" or os.getenv("IMAGE_PROVIDER")!="cloudflare" or os.getenv("CF_OWNER_CONFIRMED_FREE_ONLY")!="true":
        raise RuntimeError("Only the approved private free workflow may render")
    cfg=json.loads(BRIEF.read_text())
    rows=cfg["rows"]
    if len(rows)!=20 or cfg["language"]!="hi":
        raise RuntimeError("Unexpected locked editorial brief")
    d.standards.STYLE_BLOCK=STYLE
    lines=[r["narration"] for r in rows]
    lengths=[]
    pcm=[]
    for i,start in enumerate(range(0,len(lines),3),1):
        samples,times=chapter(lines[start:start+3],i)
        pcm.append(samples); lengths.extend(times)
    duration=sum(lengths)
    if not 280<=duration<=480:
        raise RuntimeError("Long narration runtime outside 280–480s")
    narration=OUT/"kore-narration.wav"
    narration.write_bytes(g.wav_bytes(np.concatenate(pcm)))
    cap=captioning.save_srt(lines,lengths,OUT/"captions_hi.srt")
    captioning.validate_srt(cap,duration)
    salvage_existing_scene(rows)
    paths=pictures(rows)
    edits=[{"camera":x["camera"],"transition":"cut","overlay_type":"none","overlay_text":"",
            "shot_type":"detail" if x["camera"]=="detail" else "illustration",
            "subject":x["visual"],"single_action":"cinematic reveal"} for x in rows]
    raw=d.render_language(paths,lengths,narration,"hi",edits)
    movie=OUT/"Qutb-Minar-Hindi-Preview.mp4"
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-y","-i",str(raw),"-i",str(cap),"-map","0:v:0","-map","0:a:0","-map","1:0","-c:v","copy","-c:a","copy","-c:s","mov_text","-metadata:s:s:0","language=hin","-movflags","+faststart",str(movie)],check=True)
    d.standards.validate_video(movie,duration)
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(movie),"-map","0:v:0","-map","0:a:0","-f","null","-"],check=True)
    _,segments,_=shot_density.long_timeline(paths,lengths,edits)
    record={"title":cfg["title"],"seconds":round(duration,2),"voice":"Kore","unique_illustrations":len(paths),
            "editorial_shots":len(segments),"sha256":sha(movie),"brief_sha256":sha(BRIEF),"published":False,"passed":True,
            "approved_images":json.loads((OUT/"checkpoints"/"approved-images.json").read_text())}
    write(OUT/"long-preview-receipt.json",record)
    print("QUTB_LONG_PREVIEW_VERIFIED",round(duration,2),len(paths),flush=True)

if __name__=="__main__":
    main()
