"""Build short ancient-history previews with approved image-model art and local audio."""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from urllib import error, request
import wave
from PIL import Image, ImageEnhance, ImageFilter, ImageOps, ImageStat

MODEL="@cf/black-forest-labs/flux-1-schnell"
WIDTH, HEIGHT, FPS = 720, 1280, 24
VOICES={"hi":"hi","en":"en-us"}
KOKORO_VOICES={"hi":("h","hf_alpha"),"en":("a","am_michael")}


def kokoro_voice(b, speed=.98):
    """Load once, cook individual subtitle-aligned lines off-network after model download."""
    import numpy as np
    from kokoro import KPipeline

    code, voice=KOKORO_VOICES[b["language"]]
    pipe=KPipeline(lang_code=code,repo_id="hexgrad/Kokoro-82M")

    def speak(text, path):
        pieces=[]
        for part in pipe(text,voice=voice,speed=speed):
            audio=part.audio if hasattr(part,"audio") else part[2]
            if audio is None:
                continue
            if hasattr(audio,"detach"):
                audio=audio.detach().cpu().numpy()
            pieces.append(np.asarray(audio,dtype=np.float32).reshape(-1))
        if not pieces:
            raise ValueError("Kokoro returned empty narration")
        pcm=np.concatenate(pieces)
        if not np.isfinite(pcm).all() or len(pcm)<2400 or len(pcm)>24_000*15:
            raise ValueError("Kokoro narration length or samples invalid")
        live=np.flatnonzero(np.abs(pcm)>.014)
        if len(live)<400:
            raise ValueError("Kokoro produced a nearly silent line")
        # Leave margin around audible vowels and consonants; don't remove internal pauses.
        pcm=pcm[max(0,live[0]-1920):min(len(pcm),live[-1]+2400)]
        with wave.open(str(path),"wb") as out:
            out.setparams((1,2,24000,0,"NONE","not compressed"))
            out.writeframes((np.clip(pcm,-.99,.99)*32767).astype("<i2").tobytes())

    return speak


def bounded(value, name, limit):
    if not isinstance(value,str) or not value.strip() or len(value)>limit or any(ord(c)<32 for c in value):
        raise ValueError(f"invalid {name}")
    return value.strip()


def brief(b):
    ident=bounded(b.get("id"),"episode id",60)
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*",ident):
        raise ValueError("invalid episode id")
    if b.get("language") not in VOICES:
        raise ValueError("select Hindi or English")
    bounded(b.get("title"),"title",110)
    bounded(b.get("style"),"shared visual style",650)
    src=b.get("sources")
    if not isinstance(src,list) or not 1<=len(src)<=8:
        raise ValueError("provide specific evidence links")
    source_ids=set()
    for s in src:
        ident=bounded(s["id"],"source id",28)
        if ident in source_ids or not re.fullmatch(r"https://[A-Za-z0-9.-]+/[^\s]{1,350}",s["url"]):
            raise ValueError("use one unique ID per HTTPS evidence page")
        source_ids.add(ident)
    beats=b.get("beats")
    if not isinstance(beats,list) or not 4<=len(beats)<=6:
        raise ValueError("the preview accepts four to six narrated beats")
    for scene in beats:
        bounded(scene.get("image_prompt"),"image direction",750)
        bounded(scene.get("narration"),"narration",150)
        cited=scene.get("sources")
        if not isinstance(cited,list) or not cited or not set(cited)<=source_ids:
            raise ValueError("each narrated beat needs listed source IDs")
    return b


def prompt(b, row):
    return ("Vertical 9:16 original illustration, main action centered with margin around the figure; no text. "
            +"Keep this identical character and look across the story: "+b["style"]+" Show only this action: "+row["image_prompt"])


def graphic(raw, min_size=320):
    if len(raw)>12_000_000:
        raise ValueError("oversized art")
    with Image.open(io.BytesIO(raw)) as im:
        if im.format not in ("PNG","JPEG","WEBP") or min(im.size)<min_size or max(im.size)>5000:
            raise ValueError("invalid image dimensions or format")
        im.load()
        out=ImageOps.exif_transpose(im).convert("RGB")
    if max(ImageStat.Stat(out.resize((64,64))).stddev)<8:
        raise ValueError("blank or nearly solid illustration")
    return out


def model_image(text, account, token):
    if not re.fullmatch(r"[a-f0-9]{32}",account) or not token:
        raise ValueError("missing configured image-model credentials")
    url=f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{MODEL}"
    req=request.Request(url,json.dumps({"prompt":text,"steps":4}).encode(),
                        {"Authorization":f"Bearer {token}","Content-Type":"application/json"},method="POST")
    try:
        with request.urlopen(req,timeout=65) as res:
            raw=res.read(12_000_001)
            if res.headers.get_content_type()=="application/json":
                data=json.loads(raw)
                if data.get("success") is not True:
                    raise ValueError("image request did not succeed")
                raw=base64.b64decode(data["result"]["image"],validate=True)
    except error.HTTPError as exc:
        raise ValueError(f"image provider returned HTTP {exc.code}; no retry or paid fallback") from None
    return raw


def generate(b,out,ask=model_image):
    # This switch is set deliberately only for an account on Workers Free
    # or when the owner has already verified enough free allocation.
    if os.getenv("ANCIENT_IMAGE_FREE_CONFIRMED")!="true":
        raise ValueError("verify Cloudflare free allocation and enable this pilot explicitly")
    account=os.getenv("CLOUDFLARE_ACCOUNT_ID","")
    token=os.getenv("CLOUDFLARE_API_TOKEN","")
    out.mkdir(exist_ok=False,parents=True)
    for i,row in enumerate(b["beats"],1):
        raw=ask(prompt(b,row),account,token)
        graphic(raw).save(out/f"{i:02}.jpg",quality=93)
    return out


def portrait(im):
    backdrop=ImageOps.fit(im,(WIDTH,HEIGHT)).filter(ImageFilter.GaussianBlur(37))
    backdrop=ImageEnhance.Brightness(backdrop).enhance(.63)
    foreground=ImageOps.contain(im,(WIDTH,HEIGHT),Image.Resampling.LANCZOS)
    backdrop.paste(foreground,((WIDTH-foreground.width)//2,(HEIGHT-foreground.height)//2))
    return backdrop


def capture(cmd, cwd=None, timeout=180):
    return subprocess.run(cmd,cwd=cwd,timeout=timeout,check=True,capture_output=True).stdout


def save_boards(b,sheet,out):
    im=graphic(sheet.read_bytes(),640)
    if len(b["beats"])!=4:
        raise ValueError("a four-panel sheet requires four beats")
    w,h=im.size
    for i in range(4):
        x0,x1=(0,w//2) if i%2==0 else (w//2,w)
        y0,y1=(0,h//2) if i//2==0 else (h//2,h)
        im.crop((x0,y0,x1,y1)).save(out/f"{i+1:02}.jpg",quality=94)


def subs(ms):
    secs,mi=divmod(ms,1000)
    return f"{secs//3600:02}:{secs//60%60:02}:{secs%60:02},{mi:03}"


def ffprobe(media):
    data=capture(["ffprobe","-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",str(media)])
    return float(data)


def google_voice(b, work):
    from collections import deque
    import numpy as np
    import shorts_google_voice as g
    import unicodedata

    groups=[re.split(r"(?<=[।!?\.])\s+",row["narration"]) for row in b["beats"]]
    lines=[line for group in groups for line in group if line.strip()]
    if not 4<=len(lines)<=14:
        raise ValueError("too many sentence cues for Google speech preview")
    performance=("Use friendly, story-led performance rather than plain reading. "
                 "Treat each printed line as one sentence. Leave a clearly audible pause after each sentence. "
                 "Ask the opening question with genuine curiosity. Slow down on the striking detail, "
                 "then land the last contrast with a light smile. Don't act exaggerated or add words.")
    pcm,model,voice=g.generate_full(lines,b["language"],minimum_seconds=11,maximum_seconds=55,performance=performance)
    def normalize_spelling(text):
        return unicodedata.normalize('NFD',g.normalize(text)).replace('़','')
    chunks,_=g.split_aligned(pcm,lines,g.measure(pcm,lines),normalize_for=normalize_spelling)
    pending=iter(chunks)
    planned=deque()
    # Preserve recorded speech; trim only quiet edges, leave a margin,
    # and put explicit silence between sentences, not inside a spoken word.
    target_pause=round(g.RATE*.36)
    pauses=[]
    for group in groups:
        row=[]
        for i in range(len(group)):
            part=next(pending)
            audible=np.flatnonzero(np.abs(part)>.010)
            if not len(audible):
                raise ValueError("a Google voice sentence contained no detected speech")
            start=max(0,int(audible[0])-round(g.RATE*.065))
            end=min(len(part),int(audible[-1])+round(g.RATE*.08))
            row.append(part[start:end])
            if i<len(group)-1:
                row.append(np.zeros(target_pause,dtype=np.float32))
                pauses.append(360)
        planned.append(np.concatenate(row))

    def speak(text,path):
        if not planned:
            raise ValueError("Google voice grid and script diverged")
        path.write_bytes(g.wav_bytes(planned.popleft()))
    return speak,{"provider":"Google Gemini TTS","model":model,"voice":voice,"internal_pauses_ms":pauses}


def render(b,out,art,provenance,caption_only=False,voice_model="espeak"):
    out.mkdir(exist_ok=False,parents=True)
    work=out/"work"; work.mkdir()
    if art.is_file():
        save_boards(b,art,work)
    else:
        for i in range(1,len(b["beats"])+1):
            src=art/f"{i:02}.jpg"
            if not src.is_file() or src.is_symlink():
                raise ValueError(f"missing generated art for beat {i:02}")
            graphic(src.read_bytes()).save(work/src.name,quality=93)
    for i in range(1,len(b["beats"])+1):
        alt=art/f"{i:02}-cutaway.jpg"
        graphic(alt.read_bytes()).save(work/alt.name,quality=93)
    if voice_model not in {"google","kokoro","espeak"}:
        raise ValueError("unknown preview voice")
    synth=kokoro_voice(b) if not caption_only and voice_model=="kokoro" else None
    voice_report=None
    if not caption_only and voice_model=="google":
        synth,voice_report=google_voice(b,work)
    cuts=[]; cues=[]; starts=0; audit=[]
    ff=["ffmpeg","-nostdin","-loglevel","error","-threads","2","-filter_threads","1"]
    for i,row in enumerate(b["beats"],1):
        still=work/f"{i:02}.jpg"
        fit=work/f"portrait{i:02}.png"
        with Image.open(still) as src:
            portrait(src.convert("RGB")).save(fit)
        other=work/f"portrait{i:02}-cutaway.png"
        alt=work/f"{i:02}-cutaway.jpg"
        with Image.open(alt) as src:
            portrait(src.convert("RGB")).save(other)
        voice=work/f"line{i:02}.wav"
        if caption_only:
            dur=4.6
        else:
            if synth:
                synth(row["narration"],voice)
            else:
                exe=shutil.which("espeak-ng")
                if not exe:
                    raise ValueError("install eSpeak NG, choose Kokoro, or use captions only")
                subprocess.run([exe,"-b","1","-v",VOICES[b["language"]],"-s","155","-w",str(voice),"--stdin"],
                               input=row["narration"].encode(),check=True,capture_output=True,timeout=25)
            with wave.open(str(voice),"rb") as f:
                duration=f.getnframes()/f.getframerate()
                dur=duration+(.28 if synth else .55)
        # Use shared frame counts for footage and caption start/end. No whole-video
        # generative claims: these remain actual model-drawn illustration stills.
        frames=max(3*FPS,round(dur*FPS))
        if frames>10*FPS:
            raise ValueError(f"split narration beat {i} into simpler lines")
        secs=frames/FPS
        af=["-f","lavfi","-i","anullsrc=r=24000:cl=mono"] if caption_only else ["-i",str(voice)]
        clip=work/f"clip{i:02}.mp4"
        first=max(1,round(frames*.48)); second=frames-first
        def track(src, n, reverse, name):
            z=f"1.11-0.10*on/{n}" if reverse else f"1.01+0.10*on/{n}"
            y="(ih-ih/zoom)*0.44" if reverse else "(ih-ih/zoom)*0.55"
            return (f"[{src}:v]scale={WIDTH*2}:{HEIGHT*2},zoompan=z='{z}':"
                    f"x='(iw-iw/zoom)/2':y='{y}':d=1:s={WIDTH}x{HEIGHT}:fps={FPS},"
                    f"trim=end_frame={n},setpts=PTS-STARTPTS,setsar=1[{name}]")
        f=track(0,first,False,"a")+";"+track(1,second,True,"b")+";[a][b]concat=n=2:v=1:a=0[v]"
        capture(ff+["-filter_complex_threads","1","-loop","1","-framerate",str(FPS),"-i",str(fit),
                    "-loop","1","-framerate",str(FPS),"-i",str(other)]+af+
                ["-filter_complex",f,"-map","[v]","-map","2:a:0","-frames:v",str(frames),
                 "-af","apad","-t",f"{secs:.8f}",
                 "-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p",
                 "-c:a","aac","-ar","24000","-ac","1",str(clip)])
        start_ms=round(starts*1000/FPS); starts+=frames; end_ms=round(starts*1000/FPS)
        spoken=re.sub(r"([।?!]) +",r"\1\n",row["narration"],count=1)
        cues.append(f"{i}\n{subs(start_ms)} --> {subs(end_ms)}\n{spoken}\n")
        cuts.append(f"file '{clip.name}'")
        audit.append({"beat":i,"sources":row["sources"],"start_ms":start_ms,"end_ms":end_ms,
                      "image_sha256":hashlib.sha256(still.read_bytes()).hexdigest(),
                      "cutaway_sha256":hashlib.sha256(alt.read_bytes()).hexdigest(),
                      "cutaway_start_ms":round((starts-frames+first)*1000/FPS)})
    (work/"captions.srt").write_text("\n".join(cues),encoding="utf-8")
    (work/"cuts.txt").write_text("\n".join(cuts)+"\n",encoding="utf-8")
    output=out/f"{b['id']}-{b['language']}.mp4"
    vf="subtitles=captions.srt:force_style='FontName=Noto Sans Devanagari,FontSize=12,MarginV=23,Outline=2,Alignment=2'"
    mix=[] if caption_only else ["-af","highpass=f=65,loudnorm=I=-16:TP=-1.5:LRA=8","-ar","48000","-b:a","128k"]
    capture(ff+["-f","concat","-safe","1","-i","cuts.txt","-vf",vf,"-c:v","libx264","-preset","fast","-c:a","aac"]+mix+[
             "-pix_fmt","yuv420p","-movflags","+faststart",str(output.resolve())],cwd=work)
    duration=ffprobe(output)
    if not 12<=duration<=61:
        raise ValueError("unexpected final preview duration")
    notes={"id":b["id"],"title":b["title"],"image_provenance":provenance,
           "method":"eight distinct model illustrations with moving camera, beat cutaways and captions","visual_shots":2*len(audit),"narration":"none" if caption_only else ((f"{voice_report['provider']} / {voice_report['voice']}" if voice_report else f"Kokoro-82M / {KOKORO_VOICES[b['language']][1]}") if synth else "eSpeak NG preview"),
           "voice_report":voice_report,
           "duration":duration,"sources":b["sources"],"beats":audit,"human_visual_review_required":True,"publish_allowed":False}
    (out/"report.json").write_text(json.dumps(notes,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    shutil.copyfile(work/"captions.srt",out/"captions.srt")
    return output


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("render","generate"))
    p.add_argument("brief",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--art",type=Path)
    p.add_argument("--art-source",default="operator supplied image model art")
    p.add_argument("--caption-only",action="store_true")
    p.add_argument("--voice-model",choices=("espeak","kokoro","google"),default="espeak")
    a=p.parse_args()
    b=brief(json.loads(a.brief.read_text(encoding="utf-8")))
    if a.mode=="generate":
        art=generate(b,a.output.with_name(a.output.name+"-model-art"))
        source=MODEL
    else:
        if a.art is None:
            raise SystemExit("pass model art using --art")
        art=a.art
        source=bounded(a.art_source,"model provenance",180)
    print(render(b,a.output,art,source,a.caption_only,a.voice_model))


if __name__=="__main__":
    main()
