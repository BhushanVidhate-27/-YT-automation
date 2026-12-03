"""Production gates and provider adapters for portrait Shorts."""
import base64
import io
import json
import os
import subprocess
from pathlib import Path

def make_keyframe(prompt,bible,dest):
    import requests
    from PIL import Image,ImageOps
    url="https://api.cloudflare.com/client/v4/accounts/"+os.environ["CLOUDFLARE_ACCOUNT_ID"]+"/ai/run/@cf/black-forest-labs/flux-1-schnell"
    response=requests.post(url,headers={"Authorization":"Bearer "+os.environ["CLOUDFLARE_API_TOKEN"]},json={"prompt":("Vertical cinematic frame. "+bible+" "+prompt+" No text, logos or borders.")[:1900],"steps":6},timeout=120)
    response.raise_for_status()
    binary=response.content if response.headers.get("content-type","").startswith("image/") else base64.b64decode(response.json()["result"]["image"])
    with Image.open(io.BytesIO(binary)) as im:
        if min(im.size)<256: raise ValueError("Low resolution keyframe")
        ImageOps.fit(im.convert("RGB"),(576,1024)).save(dest,quality=95)
    return dest

def generate_motion(images,plan,out,lang,generate,check):
    accepted={}
    records=[]
    for attempt in range(3):
        pending=sorted(set(images)-set(accepted))
        if not pending: break
        # Keep successful clips; submit only missing or rejected shots.
        revised={i:{"single_action":plan[i]["single_action"]+(" Clear continuous subject movement, stable geometry." if attempt else "")} for i in pending}
        found=generate(images,revised,pending,out,portrait=True)
        for i in pending:
            try:
                if i not in found: raise RuntimeError("missing GPU clip")
                check(found[i])
                accepted[i]=found[i]
                records.append({"shot":i,"attempt":attempt+1,"accepted":True})
            except (RuntimeError,ValueError,OSError,subprocess.SubprocessError) as exc:
                records.append({"shot":i,"attempt":attempt+1,"accepted":False,"reason":str(exc)})
        (out/f"motion_review_{lang}.json").write_text(json.dumps(records,indent=2))
    if set(accepted)!=set(images):
        raise RuntimeError("Motion quality retries exhausted; no still fallback")
    return accepted

def sound_mix(out,lang,beats):
    # Original subtle transition accents; no copyrighted music.
    import numpy as np
    import soundfile as sf
    parts=[]
    for i,_ in enumerate(beats):
        x,rate=sf.read(out/f"{lang}_{i}.wav",dtype="float32")
        if rate!=24000: raise ValueError("Unexpected narration rate")
        if i:
            n=min(len(x),int(rate*.09))
            t=np.arange(n)/rate
            x[:n]+=0.012*np.sin(2*np.pi*(260*t+1800*t*t))*np.sin(np.pi*np.arange(n)/max(1,n))**2
        parts.append(x)
    dest=out/f"mix_{lang}.wav"
    sf.write(dest,np.clip(np.concatenate(parts),-1,1),24000)
    return dest

def verify_final(path,expected):
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)],text=True,timeout=30))
    video=next(s for s in info["streams"] if s["codec_type"]=="video")
    audio=next(s for s in info["streams"] if s["codec_type"]=="audio")
    duration=float(info["format"]["duration"])
    if (video["width"],video["height"],video["codec_name"],video["pix_fmt"])!=(720,1280,"h264","yuv420p") or audio["codec_name"]!="aac":
        raise RuntimeError(f"Invalid delivery encoding: video={video.get('codec_name')} "
                           f"{video.get('width')}x{video.get('height')} "
                           f"{video.get('pix_fmt')} range={video.get('color_range')}; "
                           f"audio={audio.get('codec_name')}; need H.264 720x1280 yuv420p and AAC")
    if not 24<=duration<=60 or abs(duration-expected)>.15:
        raise RuntimeError("Delivery duration mismatch")
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(path),"-f","null","-"],check=True,timeout=180)
