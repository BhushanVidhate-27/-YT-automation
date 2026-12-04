"""One-night source-locked water-clock explainer; Google speech and model art only."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import unicodedata
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps
import shorts_google_voice as g
from ancient_image_short import graphic

BASE = Path("creative/water-clock-dec05/story.json")
STORY = json.loads(BASE.read_text())
SCENES = STORY["scenes"]
DIGEST = hashlib.sha256(BASE.read_bytes()).hexdigest()
ART = Path("water-art")
AUDIO = Path("water-voice")
OUT = Path("water-output")
FPS = 24
TTS_VOICES = {"hi": "Kore", "en": "Charon"}
STYLE = ("Landscape 16:9, illustrated animated cinematic storybook, fine-grain ochre stone, deep indigo night, warm amber oil-lamp light, teal water, central Egyptian stick-figure with identical round cream head and black thin limbs, linen sand-colored tunic and narrow teal cloth belt. Expressive simple eyebrows. Authentic ancient Egyptian setting, no modern objects, no text or numbers, no reframing borders, main action easily visible at phone size; fit the main subject and water line inside the central horizontal band so a 16:9 crop preserves them. Original illustrated reconstruction, not archaeological photo. ")


def ff(args, timeout=300):
    return subprocess.run(["ffmpeg", "-nostdin", "-v", "error"]+args,check=True,timeout=timeout,
                          capture_output=True,text=True).stdout


def retry_transient(f):
    for i in range(3):
        try:
            return f()
        except g.VoiceUnavailable as e:
            if not any(str(e).endswith(str(c)) for c in (429, 500, 502, 503, 504)) or i==2:
                raise
            time.sleep(3+5*i)



def split_chapter_scenes(pcm, passages, verdict):
    """Fallback from sentence timing to verified whole scenes, never guessed cue times."""
    rows=verdict.get("scenes",[])
    if (verdict.get("extra_speech") is not False or len(rows)!=3 or
            g.normalize(verdict.get("transcript",""))!=g.normalize(" ".join(passages))):
        raise g.VoiceUnavailable("Chapter transcript did not match approved narration")
    seconds=len(pcm)/g.RATE
    spans=[]
    for i,(line,row) in enumerate(zip(passages,rows)):
        a,b=float(row["start"]),float(row["end"])
        if (row.get("id")!=i or g.normalize(row.get("heard",""))!=g.normalize(line)
                or not 0<=a<b<=seconds+.20 or (spans and a<spans[-1][1]-.36)):
            raise g.VoiceUnavailable("Chapter scene identification or timing did not verify")
        spans.append((a,b))
    if spans[0][0]>1.1 or seconds-spans[-1][1]>1.6:
        raise g.VoiceUnavailable("Unexpected chapter edge timing")
    cuts=[0]
    for previous,next_scene in zip(spans,spans[1:]):
        expected=(previous[1]+next_scene[0])/2
        candidates=range(max(cuts[-1]+4*g.RATE,int((expected-.48)*g.RATE)),
                         min(len(pcm)-240,int((expected+.48)*g.RATE)),240)
        def rms(n):
            return float(np.sqrt(np.mean(np.square(pcm[n-160:n+160]))))
        cut=min(candidates,key=lambda n:rms(n)+.003*abs(n/g.RATE-expected),default=-1)
        if cut<0 or rms(cut)>.022:
            raise g.VoiceUnavailable("Could not confirm a quiet cut between approved scenes")
        cuts.append(cut)
    cuts.append(len(pcm))
    return [pcm[a:b] for a,b in zip(cuts,cuts[1:])]


def voice(lang):
    folder=AUDIO/lang
    folder.mkdir(parents=True,exist_ok=True)
    os.environ[f"GOOGLE_TTS_VOICE_{lang.upper()}"]=TTS_VOICES[lang]
    original=g.normalize
    def normalized(s):
        return unicodedata.normalize("NFD", original(s)).replace("़","")
    if lang=="hi":
        g.normalize=normalized
    base=g.direction
    g.direction=lambda code: base(code)+(" Treat this as the next chapter of the same ancient-world story. "
              "Use storytelling emphasis, not broadcasting. Read cleanly at around 155 words per minute, "
              "with a short audible pause at sentence boundaries, and no voice before or after the text.")
    report={"script_sha256":DIGEST,"language":lang,"provider":"Google Gemini TTS","model":g.MODEL,
            "voice":TTS_VOICES[lang],"scenes":[]}
    for start in range(0,len(SCENES),3):
        chapter=folder/f"part-{start:02}.json"
        if chapter.is_file():
            saved=json.loads(chapter.read_text())
            if saved.get("sha")==DIGEST and all((folder/x["file"]).is_file() for x in saved["scenes"]):
                report["scenes"].extend(saved["scenes"])
                continue
        groups=[re.split(r"(?<=[.!?।])\s+",scene[lang]) for scene in SCENES[start:start+3]]
        lines=[s for group in groups for s in group]
        raw=folder/f"part-{start:02}-{DIGEST[:12]}-raw.wav"
        if raw.is_file():
            pcm,rate=g.sf.read(raw,dtype="float32")
            if rate!=g.RATE:
                raise RuntimeError("Cached original audio has the wrong rate")
        else:
            pcm,model,spoken_voice=retry_transient(lambda:g.generate_full(lines,lang))
            if model!=g.MODEL or spoken_voice!=TTS_VOICES[lang]:
                raise RuntimeError("Unexpected TTS provider model or voice")
            raw.write_bytes(g.wav_bytes(pcm))
        pos=0
        chapter_metadata=[]
        clean_cues=True
        try:
            chunks,_=g.split_aligned(pcm,lines,retry_transient(lambda:g.measure(pcm,lines)))
        except g.VoiceUnavailable:
            clean_cues=False
            passages=[" ".join(group) for group in groups]
            chunks=split_chapter_scenes(pcm,passages,retry_transient(lambda:g.measure(pcm,passages)))
            print(f"{lang}: same Google audio retained; verified scene timing only.",flush=True)
        for j,group in enumerate(groups):
            rel=[]
            if clean_cues:
                frames=[]
                t=0
                for sentence,chunk in zip(group,chunks[pos:pos+len(group)]):
                    rel.append({"text":sentence,"start":t,"end":t+len(chunk)/g.RATE})
                    frames.append(chunk)
                    t+=len(chunk)/g.RATE
                pos+=len(group)
                audio=np.concatenate(frames)
            else:
                audio=chunks[j]
                t=len(audio)/g.RATE
            path=f"scene-{start+j:02}.wav"
            (folder/path).write_bytes(g.wav_bytes(audio))
            chapter_metadata.append({"file":path,"cues":rel,"seconds":t})
        chapter.write_text(json.dumps({"sha":DIGEST,"scenes":chapter_metadata},ensure_ascii=False))
        report["scenes"].extend(chapter_metadata)
        print(f"Verified Google narration: {lang}, chapter {start//3+1}",flush=True)
    if len(report["scenes"])!=12:
        raise ValueError("Incomplete approved audio")
    (folder/"narration.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))


def image():
    if os.getenv("IMAGE_FREE_ONLY")!="true":
        raise RuntimeError("Free-only image account confirmation required")
    account=os.getenv("CLOUDFLARE_ACCOUNT_ID","")
    token=os.getenv("CLOUDFLARE_API_TOKEN","")
    if not re.fullmatch(r"[a-f0-9]{32}",account) or not token:
        raise RuntimeError("Missing configured Cloudflare image credentials")
    import urllib.error
    import urllib.request
    ART.mkdir(exist_ok=True)
    for i,s in enumerate(SCENES):
        target=ART/f"{i:02}.jpg"
        if target.is_file():
            graphic(target.read_bytes())
            continue
        request=urllib.request.Request(
            f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/@cf/black-forest-labs/flux-1-schnell",
            json.dumps({"prompt":STYLE+s["shot"],"steps":4}).encode(),
            {"Authorization":"Bearer "+token,"Content-Type":"application/json"},
            method="POST")
        try:
            with urllib.request.urlopen(request,timeout=65) as res:
                raw=res.read(12_000_001)
                if res.headers.get_content_type()=="application/json":
                    raw=base64.b64decode(json.loads(raw)["result"]["image"],validate=True)
        except urllib.error.HTTPError as exc:
            reason="free allocation or rate limit" if exc.code==429 else "provider error"
            raise RuntimeError(f"Cloudflare image {i+1}/12 stopped: {reason} HTTP {exc.code}") from None
        src=graphic(raw,512)
        ImageOps.fit(src,(1920,1080),Image.Resampling.LANCZOS).save(target,quality=94)
        print(f"Model illustration {i+1}/12 ready",flush=True)


def timestamp(t):
    seconds,ms=divmod(round(t*1000),1000)
    return f"{seconds//3600:02}:{seconds//60%60:02}:{seconds%60:02},{ms:03}"


def make_cover(lang):
    from PIL import features
    if lang=="hi" and not features.check_feature("raqm"):
        raise RuntimeError("Hindi cover requires shaping support")
    im=Image.open(ART/"01.jpg").convert("RGB")
    im=ImageOps.fit(im,(1280,720))
    draw=ImageDraw.Draw(im)
    title=STORY["label"][lang]
    fontname=("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf" if lang=="hi" else
              "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf")
    font=ImageFont.truetype(fontname,86)
    width=round(draw.textlength(title,font=font))
    draw.rounded_rectangle((42,52,42+width+64,187),22,fill="#142032")
    draw.text((74,118),title,font=font,fill="#fff1ca",anchor="lm")
    im.save(OUT/f"cover_{lang}.jpg",quality=92,optimize=True)


def contact_sheet():
    sheet=Image.new("RGB",(1440,810))
    for i in range(12):
        im=ImageOps.fit(Image.open(ART/f"{i:02}.jpg"),(360,270))
        sheet.paste(im,((i%4)*360,(i//4)*270))
    sheet.save(OUT/"review-board.jpg",quality=90)


def render(lang):
    OUT.mkdir(exist_ok=True)
    folder=AUDIO/lang
    voice=json.loads((folder/"narration.json").read_text())
    if voice["script_sha256"]!=DIGEST or voice["voice"]!=TTS_VOICES[lang] or len(voice["scenes"])!=12:
        raise ValueError("Script/audio approval mismatch")
    work=Path(f"water-work-{lang}")
    work.mkdir(exist_ok=True)
    cuts=[]
    ts=0
    cues=[]
    shots=[]
    for i,row in enumerate(voice["scenes"]):
        art=ART/f"{i:02}.jpg"
        wav=folder/row["file"]
        with wave.open(str(wav),"rb") as audio:
            dur=audio.getnframes()/audio.getframerate()
        if not 4<=dur<=29:
            raise ValueError("Weak or extended scene")
        frames=round(dur*FPS)+7
        secs=frames/FPS
        # Two distinct framings per scene without inventing character animation.
        # Cut back to wide for reveals; hold close for the physical detail.
        zoomrange=(1.08,1.13) if i%3==1 else (1.02,1.11)
        z0,z1=zoomrange
        az=(z1-z0)/frames
        zoom=f"if(lt(on,{frames//2}),{z0:.3f}+on*{az:.6f},{z1+.04:.3f}+(on-{frames//2})*{az/2:.6f})"
        vf=f"scale=3000:-1,zoompan=z='{zoom}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d={frames}:s=1920x1080:fps=24,setsar=1"
        path=work/f"cut{i:02}.mp4"
        ff(["-y","-filter_threads","1","-i",str(art),"-i",str(wav),"-vf",vf,
            "-frames:v",str(frames),"-t",str(secs),"-af","apad","-ar","48000",
            "-c:v","libx264","-threads","2","-preset","veryfast","-crf","19",
            "-pix_fmt","yuv420p","-c:a","aac","-b:a","128k",str(path)],timeout=245)
        cuts.append(f"file '{path.resolve()}'")
        shots.extend([ts,ts+frames//2/FPS])
        for cue in row["cues"]:
            cues.append((ts+cue["start"],ts+cue["end"],cue["text"]))
        ts+=secs
    if not 120<=ts<=270:
        raise RuntimeError("Long video duration outside scope")
    out=OUT/f"water_clock_{lang}.mp4"
    listfile=work/"cuts.txt"
    listfile.write_text("\n".join(cuts)+"\n")
    captionfile=OUT/f"captions_{lang}.srt"
    captionfile.write_text("\n".join(f"{i}\n{timestamp(a)} --> {timestamp(b)}\n{sentence}\n"
                                     for i,(a,b,sentence) in enumerate(cues,1)),encoding="utf-8")
    # Burn aligned sentence captions: publishing tokens are not granted captions.insert.
    draw=(f"subtitles={captionfile}:force_style='FontName=Noto Sans{(' Devanagari' if lang=='hi' else '')},"
          "FontSize=18,MarginV=18,Outline=1.4,Shadow=0.4,Alignment=2'")
    # Do not burn partial or approximate captions for any unverified chapter.
    sub_filter=["-vf",draw] if all(row["cues"] for row in voice["scenes"]) else []
    if not sub_filter:
        captionfile.unlink()
    ff(["-y","-f","concat","-safe","0","-i",str(listfile)]+sub_filter+[
        "-c:v","libx264","-threads","2","-preset","fast","-crf","19","-pix_fmt","yuv420p",
        "-af","highpass=f=62,loudnorm=I=-16:TP=-1.5:LRA=8",
        "-c:a","aac","-ar","48000","-b:a","160k","-movflags","+faststart",str(out)],timeout=1600)
    p=subprocess.run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(out)],
                     check=True,capture_output=True,text=True)
    info=json.loads(p.stdout)
    stream=next(x for x in info["streams"] if x["codec_type"]=="video")
    duration=float(info["format"]["duration"])
    assert (stream["width"],stream["height"])==(1920,1080) and abs(duration-ts)<2.0
    assert any(s["codec_type"]=="audio" for s in info["streams"])
    make_cover(lang)
    contact_sheet()
    report={"language":lang,"duration":duration,"voice":voice["voice"],"provider":voice["provider"],
            "source_urls":STORY["sources"],"script_sha256":DIGEST,"cut_times":shots,
            "art_model":"Cloudflare FLUX.1 Schnell or operator-approved model-art checkpoint",
            "media_sha256":hashlib.sha256(out.read_bytes()).hexdigest()}
    (OUT/f"report_{lang}.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(f"Verified {lang} 1080p long: {duration:.1f}s, {len(shots)} framings",flush=True)


if __name__=="__main__":
    {"voice":voice,"image":image,"render":render}[sys.argv[1]](*sys.argv[2:])
