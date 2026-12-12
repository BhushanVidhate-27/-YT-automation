"""Run the existing private documentary pipeline on an editorially locked Jerimalai brief."""
import base64, hashlib, io, json, math, os, re, subprocess
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps, ImageStat
import soundfile as sf
import documentary_v2 as d
import captioning
from drive_handoff import drive_client, create_folder, list_children, upload_file, download_media
import shorts_google_voice as g
import shot_density

STYLE=("Cinematic archaeological documentary illustration. Photoreal tactile artifacts and landscapes with understated "
       "hand-illustrated details, no diagram or collage. Underwater cobalt and teal with dappled white shafts of daylight; "
       "artifact inserts have deep charcoal shadows and warm red-gold raking light. A clear close or wide shot, realistic subject "
       "scale, intentional depth. 16:9 landscape with the subject safe inside the central 55 percent of frame. "
       "No modern equipment in ancient scenes, no text, no watermark.")
OUT=d.OUT
VOICE_MIN=165
VOICE_MAX=245
def normalize(text):
    text=re.sub(r"\b(?:42,?000)\b","forty two thousand",text,flags=re.I)
    return original_normalize(text)
original_normalize=g.normalize
g.normalize=normalize

def motion_hook(lines,metadata):
    chunks=[]; lengths=[]
    chapter_ranges=[(0,4)]+[(i,i+1) for i in range(4,len(lines))]
    for chapter,(start,stop) in enumerate(chapter_ranges,1):
        target=OUT/f"chapter_{chapter:02d}.wav"
        j=target.with_suffix(".json")
        expected=hashlib.sha256("\n".join(lines[start:stop]).encode()).hexdigest()
        if target.is_file() and j.is_file():
            q=json.loads(j.read_text())
            if q["script"]!=expected or q["voice"]!="Charon" or hashlib.sha256(target.read_bytes()).hexdigest()!=q["sha"]:
                raise RuntimeError("Saved Charon chapter doesn't match locked story")
            part,sr=sf.read(target,dtype="float32")
            if sr!=g.RATE:raise RuntimeError("Invalid Charon chapter sample rate")
            ch_lengths=q["lengths"]
        else:
            original=lines[start:stop]
            if len(original)!=1:raise RuntimeError("Verified opening required")
            pcm,model,voice=g.generate_full(original,"en",chapter_min=4,chapter_max=17,
                performance="Read this short passage exactly once, from the first word without delay. Brisk natural speech; pause only where punctuation calls for it.")
            if voice!="Charon" or model!="gemini-3.8-flash-lite-tts":
                raise RuntimeError("Configured voice doesn't match Uluburun")
            alignment=g.measure(pcm,original)
            heard=alignment.get("scenes",[])
            if (alignment.get("extra_speech") is not False or normalize(alignment.get("transcript",""))!=normalize(original[0])
                    or len(heard)!=1 or heard[0].get("id")!=0 or normalize(heard[0].get("heard",""))!=normalize(original[0])):
                raise RuntimeError("Single-scene narration transcript differs from approved script")
            # A whole verified take is one scene; retain all speech. Measure its
            # boundary from the actual PCM without trusting ASR subscene timestamps.
            active=np.flatnonzero(np.abs(pcm)>.008)
            if len(active)<g.RATE:raise RuntimeError("Narration is too quiet")
            part=pcm[max(0,active[0]-g.RATE//12):min(len(pcm),active[-1]+g.RATE//7)]
            part=np.pad(part,(0,round(g.RATE*.20)))
            ch_lengths=[len(part)/g.RATE]
            if len(ch_lengths)!=stop-start or not all(1.4<=x<=17 for x in ch_lengths):
                raise RuntimeError("Chapter narration pacing outside guard")
            target.write_bytes(g.wav_bytes(part))
            j.write_text(json.dumps({"script":expected,"voice":voice,"sha":hashlib.sha256(target.read_bytes()).hexdigest(),"lengths":ch_lengths}))
        chunks.append(part)
        lengths.extend(ch_lengths)
        print("TUNA_CHARON_CHAPTER_VERIFIED",chapter,ch_lengths,flush=True)
    voice_path=OUT/"jerimalai-charon.wav"
    voice_path.write_bytes(g.wav_bytes(np.concatenate(chunks)))
    if not VOICE_MIN<=sum(lengths)<=VOICE_MAX:
        raise RuntimeError("Narration outside private long preview runtime")
    return voice_path,lengths

def contact(images,path):
    sheet=Image.new("RGB",(900,505))
    for i,img in enumerate(images):
        with Image.open(img) as im:
            frame=ImageOps.fit(im.convert("RGB"),(180,101))
        sheet.paste(frame,((i%5)*180,(i//5)*101))
    sheet.save(path,"JPEG",quality=67)

def main():
    if os.getenv("PUBLISH")!="false" or os.getenv("IMAGE_PROVIDER")!="cloudflare" or os.getenv("CF_OWNER_CONFIRMED_FREE_ONLY")!="true":
        raise RuntimeError("Only the authorized no-cost private workflow is permitted")
    cfg=json.loads(Path("creative/dec12-jerimalai/brief.json").read_text())
    rows=cfg["rows"]
    if len(rows)!=20 or cfg["language"]!="en":
        raise RuntimeError("Unexpected storyboard")
    scenes=[x["narration"] for x in rows]
    voice,lengths=motion_hook(scenes,cfg)
    cap=captioning.save_srt(scenes,lengths,OUT/"captions_en.srt")
    captioning.validate_srt(cap,sum(lengths))
    d.standards.STYLE_BLOCK=STYLE
    files=[]
    for i,row in enumerate(rows):
        # Use actual provider illustrations. Never call the documentary's
        # general media fallback path when an image request fails.
        f=d.image(row["visual"],i,topic=cfg["title"],narration=row["narration"],fallback=False)
        with Image.open(f) as art:
            if min(art.size)<512 or max(ImageStat.Stat(art.convert("RGB").resize((48,48))).stddev)<9:
                raise RuntimeError("Image failed visual signal check")
        files.append(f)
        print("TUNA_ART_VERIFIED",i+1,flush=True)
    if len(set(hashlib.sha256(x.read_bytes()).hexdigest() for x in files))!=len(rows):
        raise RuntimeError("Duplicate illustration detected")
    contact(files,OUT/"tuna-contact.jpg")
    print("TUNA_CONTACT="+base64.b64encode((OUT/"tuna-contact.jpg").read_bytes()).decode(),flush=True)
    edits=[{"camera":x["camera"],"transition":"cut","overlay_type":"none","overlay_text":"",
            "shot_type":"detail" if x["camera"]=="detail" else "illustration",
            "subject":x["visual"],"single_action":"cinematic reveal"} for x in rows]
    raw=d.render_language(files,lengths,voice,"en",edits)
    video=OUT/"How-Did-Humans-Catch-Tuna-Jerimalai-Private-Preview.mp4"
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-y","-i",str(raw),"-i",str(cap),"-map","0:v:0","-map","0:a:0","-map","1:0","-c:v","copy","-c:a","copy","-c:s","mov_text","-metadata:s:s:0","language=eng","-movflags","+faststart",str(video)],check=True)
    d.standards.validate_video(video,sum(lengths))
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(video),"-map","0:v:0","-map","0:a:0","-f","null","-"],check=True)
    _,durations,_=shot_density.long_timeline(files,lengths,edits)
    record={"title":cfg["title"],"seconds":round(sum(lengths),2),"voice":"Charon","unique_illustrations":len(files),"editorial_shots":len(durations),"no_substitutes":True,"published":False,"sha256":hashlib.sha256(video.read_bytes()).hexdigest()}
    svc=drive_client()
    root=os.environ["GOOGLE_DRIVE_FOLDER_ID"]
    if root!="1wu9gX7VPDcEj1zJt6bIp9adk0tj2lwNS":raise RuntimeError("Wrong English Drive root")
    folder=create_folder(svc,root,"Private English Long — Jerimalai Tuna (Dec 12)")
    if list_children(svc,folder,video.name):raise RuntimeError("Existing film must be reconciled, no duplicates")
    asset=upload_file(svc,folder,video)
    readback=OUT/"verified-remote.mp4"
    download_media(svc,asset["drive_id"],readback)
    if hashlib.sha256(readback.read_bytes()).hexdigest()!=record["sha256"]:raise RuntimeError("Private film digest mismatch")
    readback.unlink()
    record.update(file=asset["drive_id"],folder=folder)
    (OUT/"long-preview-receipt.json").write_text(json.dumps(record))
    upload_file(svc,folder,OUT/"long-preview-receipt.json")
    print("TUNA_PRIVATE_VERIFIED",json.dumps(record),flush=True)
if __name__=="__main__":
    main()
