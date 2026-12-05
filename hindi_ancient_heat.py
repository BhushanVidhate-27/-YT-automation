"""Hindi heat-survival edit: Google narration, original model art and technical motion graphics."""
import base64
import hashlib
from difflib import SequenceMatcher
import io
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

BASE = Path("creative/hindi-ancient-heat/story.json")
STORY = json.loads(BASE.read_text())
SCENES = STORY["scenes"]
DIGEST = hashlib.sha256(BASE.read_bytes()).hexdigest()
ART = Path("heat-art")
AUDIO = Path("heat-voice")
OUT = Path("heat-output")
FPS = 24
TTS_VOICES = {"hi": "Kore", "en": "Charon"}
STYLE = ("A single uninterrupted wide landscape cinematic image for a Hindi documentary, frame for 16:9 with all important details in the center half vertically, even if output canvas is square. "
         "Original shadow-puppet stick-figure animation and richly detailed hand-painted environment, bold simple line, tactile subtle film grain, Kalahari copper, saffron, deep midnight teal. When runner appears use consistent dark umber round head, tall thin dark limbs, dark rust scarf and simple muted neutral tunic, expressive silhouette. When animal appears it is a natural greater kudu, elongated ears, spiral horns, natural tan coat with thin white flank stripes. "
         "Striking purposeful framing, exceptionally clean negative space, restrained color. No words, borders, logos, watermark, comic panels, gore or weapons; not a photograph. ")


def ff(args, timeout=300):
    return subprocess.run(["ffmpeg", "-nostdin", "-v", "error"]+args,check=True,timeout=timeout,
                          capture_output=True,text=True).stdout


def checked_google_request(model,payload):
    key=os.getenv("GEMINI_API_KEY","").strip()
    if not key:raise g.VoiceUnavailable("Missing Gemini API key")
    if not re.fullmatch(r"gemini-[a-zA-Z0-9.-]+",model):
        raise ValueError("Invalid voice model")
    try:
        response=g.requests.post(g.ROOT+"/"+model+":generateContent",
            headers={"x-goog-api-key":key,"Content-Type":"application/json"},
            json=payload,timeout=(10,120),allow_redirects=False)
        if response.status_code==429:
            try:
                details=(response.json().get("error") or {}).get("details") or []
                quota=" ".join(str(v.get(k,"")) for d in details for v in d.get("violations",[]) if isinstance(v,dict) for k in ("quotaMetric","quotaId")).lower()
            except (ValueError,TypeError,AttributeError):
                quota=""
            failure_mode="daily" if "perday" in quota or "per_day" in quota else ("per-minute" if "perminute" in quota or "per_minute" in quota else "undisclosed")
            print(f"Google rejected {model}: {failure_mode} quota response",flush=True)
            if failure_mode=="daily":
                raise g.VoiceUnavailable("Google daily quota exhausted; wait for reset")
        if response.status_code!=200:
            raise g.VoiceUnavailable("Google voice/alignment HTTP "+str(response.status_code))
        candidate=response.json()["candidates"][0]
        if candidate.get("finishReason","STOP")!="STOP":
            raise g.VoiceUnavailable("Incomplete Google response")
        return candidate["content"]["parts"]
    except (g.requests.RequestException,KeyError,IndexError,TypeError,ValueError) as exc:
        raise g.VoiceUnavailable("Google audio request failed: "+type(exc).__name__) from None

g.request=checked_google_request


def retry_transient(f):
    for i in range(3):
        try:
            return f()
        except g.VoiceUnavailable as e:
            if not any(str(e).endswith(str(c)) for c in (429, 500, 502, 503, 504)) or i==2:
                raise
            time.sleep((26+28*i) if str(e).endswith('429') else (3+5*i))




def close_script(heard, expected):
    a,b=g.normalize(heard),g.normalize(expected)
    return a==b or (len(a)>=24 and len(b)>=24 and SequenceMatcher(None,a,b,autojunk=False).ratio()>=.92)

def accept_whole(pcm, passages, label):
    first=retry_transient(lambda:g.measure(pcm,passages))
    full=" ".join(passages)
    if first.get("extra_speech") is False and close_script(first.get("transcript",""),full):
        return pcm
    # If TTS adds an intro or repeats a passage, isolate only the measured approved speech.
    # The cut is accepted only after an independent second transcript of the shortened WAV.
    rows=first.get("scenes") or []
    if len(rows)==1 and rows[0].get("id")==0 and close_script(rows[0].get("heard",""),full):
        start,end=rows[0].get("start"),rows[0].get("end")
        secs=len(pcm)/g.RATE
        if isinstance(start,(float,int)) and isinstance(end,(float,int)) and 0<=start<end<=secs+.12 and (start>=.20 or secs-end>=.30):
            clip=pcm[max(0,int((start-.11)*g.RATE)):min(len(pcm),int((end+.17)*g.RATE))]
            verdict=retry_transient(lambda:g.measure(clip,passages))
            if verdict.get("extra_speech") is False and close_script(verdict.get("transcript",""),full):
                return clip
    print(f"{label}: transcript similarity={SequenceMatcher(None,g.normalize(first.get('transcript','')),g.normalize(full),autojunk=False).ratio():.3f}; extra={first.get('extra_speech')}",flush=True)
    raise g.VoiceUnavailable(label+": actual narration not confirmed")

def generate_scene(lines,lang):
    model=os.getenv("GOOGLE_TTS_MODEL",g.MODEL)
    voice=os.getenv(f"GOOGLE_TTS_VOICE_{lang.upper()}",os.getenv("GOOGLE_TTS_VOICE",TTS_VOICES[lang]))
    prompt="नीचे का पैराग्राफ एक बार, ठीक जैसा लिखा है वैसा ही बोलिए। कहानी सुनाने जैसा सहज हिंदी लहजा रखें। कोई भूमिका या अतिरिक्त शब्द नहीं।\n\n"+" ".join(lines)
    payload={"contents":[{"parts":[{"text":prompt}]}],
             "generationConfig":{"responseModalities":["AUDIO"],
                  "speechConfig":{"voiceConfig":{"prebuiltVoiceConfig":{"voiceName":voice}}}}}
    parts=g.request(model,payload)
    clips=[]
    for part in parts:
        if part.get("thought"):continue
        inline=part.get("inlineData",{})
        mime=inline.get("mimeType","")
        if not mime.lower().startswith("audio/"):continue
        raw=base64.b64decode(inline["data"],validate=True)
        if mime.lower().startswith(("audio/wav","audio/x-wav")) or raw.startswith(b"RIFF"):
            samples,rate=g.sf.read(io.BytesIO(raw),dtype="float32")
            if rate!=g.RATE or samples.ndim!=1:raise g.VoiceUnavailable("Unexpected WAV format")
        elif mime.lower().startswith(("audio/l16","audio/pcm")):
            match=re.search(r"rate\s*=\s*(\d+)",mime,re.I)
            if match and int(match.group(1))!=g.RATE:raise g.VoiceUnavailable("Unexpected PCM rate")
            if len(raw)%2:raise g.VoiceUnavailable("Incomplete PCM sample")
            samples=np.frombuffer(raw,dtype="<i2").astype(np.float32)/32768
        else:raise g.VoiceUnavailable("Unsupported audio encoding")
        clips.append(samples)
    if not clips:raise g.VoiceUnavailable("No audio returned")
    samples=np.concatenate(clips)
    if not np.isfinite(samples).all() or np.max(np.abs(samples))<.01:
        raise g.VoiceUnavailable("No usable scene voice signal")
    # Remove provider-added leading/trailing silence while keeping sentence pauses.
    stride=g.RATE//50
    usable=len(samples)//stride*stride
    blocks=samples[:usable].reshape(-1,stride)
    speech=np.flatnonzero(np.sqrt(np.mean(blocks*blocks,axis=1))>.008)
    if speech.size:
        samples=samples[max(0,(speech[0]-5)*stride):min(len(samples),(speech[-1]+11)*stride)]
    dur=len(samples)/g.RATE
    print(f"Independent narration candidate: {dur:.2f}s",flush=True)
    if not .95<=dur<=39:
        raise g.VoiceUnavailable("Independent narration duration outside limits")
    return samples,model,voice



def split_chapter_scenes(pcm, passages, verdict):
    """Fallback from sentence timing to verified whole scenes, never guessed cue times."""
    rows=verdict.get("scenes",[])
    if (verdict.get("extra_speech") is not False or len(rows)!=3 or
            not close_script(verdict.get("transcript","")," ".join(passages))):
        raise g.VoiceUnavailable("Chapter transcript did not match approved narration")
    seconds=len(pcm)/g.RATE
    spans=[]
    for i,(line,row) in enumerate(zip(passages,rows)):
        a,b=float(row["start"]),float(row["end"])
        if (row.get("id")!=i or not close_script(row.get("heard",""),line)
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
    g.direction=lambda code: base(code)+(" Tell this like a film, with a tension beat on the chase and a curious smile at the science reveal. "
              "Use storytelling emphasis, not broadcasting. Read conversationally around 145 words per minute, with punchier questions, "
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
        pos=0
        chapter_metadata=[]
        clean_cues=False
        passages=[" ".join(group) for group in groups]
        chunks=[]
        for j,(group,passage) in enumerate(zip(groups,passages)):
            scene_file=folder/f"verified-scene-{start+j:02}-{DIGEST[:12]}.wav"
            if scene_file.is_file():
                scene_pcm,rate=g.sf.read(scene_file,dtype="float32")
                if rate!=g.RATE:
                    raise RuntimeError("Bad audio checkpoint")
            else:
                try:
                    scene_pcm,model,speaker=retry_transient(lambda:generate_scene(group,lang))
                except g.VoiceUnavailable as exc:
                    if str(exc)!="Independent narration duration outside limits": raise
                    scene_pcm,model,speaker=retry_transient(lambda:generate_scene([passage],lang))
                if model!=g.MODEL or speaker!=TTS_VOICES[lang]:
                    raise RuntimeError("Unexpected speech provider")
                try:
                    scene_pcm=accept_whole(scene_pcm,[passage],f"scene {start+j+1}")
                except g.VoiceUnavailable as exc:
                    if not str(exc).endswith("actual narration not confirmed") or len(group)<2: raise
                    mid=(len(group)+1)//2
                    verified=[]
                    for segment in (group[:mid],group[mid:]):
                        local_prompt=" ".join(segment)
                        raw,model,speaker=retry_transient(lambda:generate_scene(segment,lang))
                        if model!=g.MODEL or speaker!=TTS_VOICES[lang]:
                            raise RuntimeError("Unexpected speech provider")
                        verified.append(accept_whole(raw,[local_prompt],f"scene {start+j+1} subpassage"))
                    scene_pcm=np.concatenate([verified[0],np.zeros(round(.20*g.RATE),dtype=np.float32),verified[1]])
                scene_file.write_bytes(g.wav_bytes(scene_pcm))
                print(f"Verified independent Google scene {start+j+1}",flush=True)
            chunks.append(scene_pcm)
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
    if len(report["scenes"])!=len(SCENES):
        raise ValueError("Incomplete approved audio")
    (folder/"narration.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))



FIXED_ART = {
  "00-0": "Epic 16:9 documentary illustration, low tracking camera beside one running greater kudu, side profile, two naturally spiral horns, rust-colored dust frozen in air; distant tiny person running with EMPTY HANDS, legs separate, no other animals; severe noon light, copper and charcoal. The animal is several body lengths in front.",
  "00-1": "Overhead extreme close-up of one pair of distinctive CLoven antelope hoofprints as simple split black marks pressed into dusty terracotta sand near bottom center. One human sandal enters from the side for scale, cropped above ankle, no animal or other body. Texture and dramatic strong light.",
  "01-1": "Side profile crop from head to hips of a single round-headed silhouette runner with simple maroon scarf in hot golden haze. A plain smooth head with nothing protruding, empty hands, lone figure. Hand-painted editorial art, very clean framing and tiny orange heat distortions in blurred background.",
  "02-0": "Reconstructed historical field documentation in the Kalahari: two fully human San trackers with dark skin and ordinary light collared field shirts and shorts stopped on a sandy track, respectfully represented from a wide angle; looking down into dirt instead of running. No animal, no safari tourist costume or ceremonial objects.",
  "02-1": "A documentary cutaway of a dark human finger touching one of two simple indented cloven hoof prints in rusty sand. Empty frame outside hand, sand and indents. Show a hoofprint, no actual animal. Photographic details in a painted illustration.",
  "04-1": "Close-up of smooth human temple and forehead, one light-reflecting water bead on the skin. Human profile, human anatomy, an expressive eye in focus and a slightly anxious eyebrow. Tight dark teal edge, sunset glaze, subtly graphic painterly image. No other subject in the frame.",
  "05-0": "Macro photograph style. A single clear sweat droplet on textured warm brown HUMAN forearm skin; the little water bead refracts a tiny amber light and sits directly on skin, sharp edge, large negative space in black-teal. No eyes, no face, no animal, no desert. Physics documentary macro beauty.",
  "05-1": "Extreme macro slow-motion science footage keyframe, one perfectly clear round water droplet suspended against plain matte deep teal black, thin sharply lit copper rim. Only a single bead of water, isolated optical study. Nothing resembling a person or animal. Clean polished bold center composition.",
  "06-0": "Macro scientific concept art, one crystal clear dome of water rests on a CARAMEL BROWN smooth horizontal surface in lower half, cool cyan highlight on its left edge, subtly diffused warm copper tracked beneath contact point. Dark plain teal upper half. Only water bead and surface, a teaching image that can be animated.",
  "06-1": "Tight side-view studio restoration of a bead of clear water on a thin horizontal matte copper-toned surface analogue for human skin. Dark navy background, simple clean empty upper two-thirds for rising vapor animation. A clear glassy half dome with tiny edge glow and soft surface detail. No human figure, no animal, no props.",
  "07-0": "Scientific macro comparison as two adjacent equal-height crops: on left smooth brown human forearm with only a few fine faint hairs; on right a thick black fur sample. Tight enough to show only the two contrasting textures, no body silhouettes. Beautiful raking copper light and midnight color accents. No captions.",
  "07-1": "Ultra macro studio close-up of two extremely fine short wispy hair strands emerging from brown human skin beside a tiny clear dew-like bead of sweat. Shallow focus, dark teal edges with amber highlights, meticulously simple studio crop. No other objects.",
  "08-0": "Overhead sunlit aerial straight down over ochre dry sand: one lone HUMAN person standing erect facing camera skyward, short round-headed silhouette and very SMALL attached shadow directly beneath the feet. Simple clean composition, no animals and no long shadow.",
  "08-1": "Graphic minimalist solar exposure teaching image, eye-level side-profile of one simple human stick silhouette standing straight, cool blue-black figure, tiny amber sun directly above at noon way over the head, no animals or extra silhouettes. Low featureless warm earth, wide blank negative space.",
  "09-0": "Cinematic artifact close-up of two very simple human brown hands gently cradling a large off-white plain ostrich eggshell container near bottom center with one tiny clean perforated opening at its top, dark neutral background. No modern hardware, no handle, no cap, no protrusions, not a jug. Cutaway hero shot.",
  "09-1": "Extreme close-up of a droplet of clean water visibly falling from a single tiny hole in the top of a tilted smooth pale egg-shaped vessel. Hard rim lighting illuminating the falling drop against a deep teal studio background. No characters or landscape, only shell and water.",
  "10-0": "Archaeological specimen macro of THREE SMALL broken eggshell fragments (not whole eggs) arranged on a matte neutral charcoal museum mount. Thin parallel hatch lines incised into off-white curved fragments, scale implied by raking amber light. Only fragments, not stones, no engraved words, no desert, no other object.",
  "10-1": "Archaeology reconstruction still life: one white oval ostrich eggshell vessel standing upright in a small shallow sand nest on dark rock at a shelter. A tiny single perforation at its top, finely incised geometric hatch marks on front, perfectly smooth egg silhouette, NO neck, handle, horns or plug. Photograph-like lithographic cinematic close-up.",
  "11-0": "Symmetric scientific split-screen titled concept WITHOUT ANY TEXT: identical smooth horizontal tan slabs under identical small sweat beads on both sides; warm clear sparse amber air left, moist blue hazy air right. Sleek studio teaching visual, balanced dark negative space above. No people or landscapes; a clean two-condition comparison.",
  "11-1": "Extreme macro of one large stationary sweat bead at center on warm brown human skin with tiny surrounding condensation beads. Heavy cool blue atmospheric blur behind it, no falling rain. A studio scientific visual, no face, no figure, no animal.",
  "12-0": "Cinematic editorial illustration of a modern controlled climate test chamber. One fully human anonymous seated adult volunteer in a light T-shirt at left and a researcher behind observation glass at right, blank teal equipment, small amber indicator lamp, no letters, minimal modern lab, no outdoors or animals. Simple silhouettes.",
  "12-1": "Tight abstract studio macro of vertical blue translucent wet glass, with a gradient of strong warm copper light behind the glass rising from bottom to top. Tiny droplets resolved crisply; no legible scale or thermometer, no figures. Simple climate-science visual, elegant dark background.",
  "13-1": "Cinematic sunset rear-view of a single smooth round-headed human stick runner without horns, empty hands and loose dark rust scarf, pausing on a sand ridge. A greater kudu far in distance, places apart, sun low and rim light amber, deep slate blue foreground and clear silhouettes.",
  "14-1": "Memorable concluding science macro, one tiny clear sweat bead at center on warm brown human skin, inside it the glow of the afternoon sun reflected naturally. Blue air fades around its edge. Only sweat and skin, no figures, no animals, no other objects. Visual echo of the earlier droplet reveal."
}


FIXED_ART_3 = {
  "00-1": "Cinematic ground-level tracking insert of a single bare human foot kicking a fan of luminous orange dust at ground contact, cropped from ankle down, no animal, no footprints and no second foot. Outdoor Kalahari, bold hard sunlight, moving dust, dramatic wide composition.",
  "08-0": "Minimal scientific graphic, perfectly vertical top-down camera looking straight down at a single upright human stick figure from overhead. Geometric diagram not a landscape: one small round human head with shoulders visible; sunlight is golden radial light flowing straight down. No visible cast shadow at all, plain flat orange backdrop. Shape must read as a straight-up human top view rather than side or overhead of someone lying down.",
  "09-0": "Stylized photoreal museum studio macro, a single large unbroken off-white ostrich egg held gently in two dark hands, centered. Egg is exactly like a plain, smooth, perfectly continuous bird egg, no holes visible from this camera, no decoration, no cap, no neck, no handle, no vessel shape. Warm brown skin contrast and cool black-teal backdrop. Nothing else.",
  "09-1": "ONE realistic bead of sweat falling DOWN past the bottom edge of a human chin as seen in extreme tight side profile. Show water bead below profile physically pulled by gravity, dramatic amber rim, plain blue-dark negative space. No shell, cup or vessel. Only a crop of human jaw and one small drop.",
  "10-1": "Art-directed archaeology reconstruction, on a dark charcoal background one single intact matte cream ostrich egg with a tiny dark hole drilled at the very top, SMALL perforation, shown in three-quarter overhead profile on a soft sand nest. Either completely undecorated or two straight simple parallel hatch scratches, NO magical geometric emblems, NO star, no ornament, no cap, no neck. Natural correct plain egg shape. Cinematic isolated detail."
}


def image():
    if os.getenv("IMAGE_FREE_ONLY")!="true":
        raise RuntimeError("Free-only image account required")
    account=os.getenv("CLOUDFLARE_ACCOUNT_ID","")
    token=os.getenv("CLOUDFLARE_API_TOKEN","")
    if not re.fullmatch(r"[a-f0-9]{32}",account) or not token:
        raise RuntimeError("Missing configured Cloudflare image credentials")
    import urllib.error, urllib.request
    ART.mkdir(exist_ok=True)
    pending=[(f"{i:02}-{j}.jpg",shot) for i,s in enumerate(SCENES) for j,shot in enumerate(s["shots"])]
    pending.append(("cover.jpg","CUSTOM YOUTUBE POSTER, bold large greater kudu silhouette on right with unmistakable spiral horns against fiery saffron Kalahari and a tiny runner below, with a huge refractive sweat droplet in the center; leave dark clear NEGATIVE SPACE on the LEFT for a three-word Hindi title to be typeset later. Striking complementary blue-orange palette; no text in art; original cover not any movie still."))
    for name,shot in pending:
        target=ART/name
        stem=Path(name).stem
        marker=ART/(name+(".v3" if stem in FIXED_ART_3 else ".v2"))
        clean=stem in FIXED_ART
        details=FIXED_ART_3.get(stem,FIXED_ART.get(stem,""))
        if target.is_file() and (not clean or marker.is_file()):
            graphic(target.read_bytes(),512)
            continue
        request=urllib.request.Request(f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/@cf/black-forest-labs/flux-1-schnell",
            json.dumps({"prompt":("Original single cinematic landscape image framed safe for 16:9; central details legible at phone size. No generated text, logo, border or watermark. "+details if clean else STYLE+shot),"steps":4}).encode(),{"Authorization":"Bearer "+token,"Content-Type":"application/json"},method="POST")
        for attempt in range(2):
            try:
                with urllib.request.urlopen(request,timeout=50) as res:
                    raw=res.read(12_000_001)
                    if res.headers.get_content_type()=="application/json":
                        raw=base64.b64decode(json.loads(raw)["result"]["image"],validate=True)
                break
            except urllib.error.HTTPError as exc:
                if exc.code not in (500,502,503,504) or attempt:
                    raise RuntimeError(f"Cloudflare stopped on {name}: HTTP {exc.code}; no further images attempted") from None
            except (TimeoutError,urllib.error.URLError):
                if attempt: raise RuntimeError(f"Cloudflare timed out on {name}; completed shots kept") from None
            time.sleep(2)
        art=graphic(raw,512)
        ImageOps.fit(art,(1920,1080),Image.Resampling.LANCZOS).save(target,quality=95)
        if clean: marker.touch()
        print("Model art ready:",name,flush=True)


def timestamp(t):
    s,ms=divmod(round(t*1000),1000)
    return f"{s//3600:02}:{s//60%60:02}:{s%60:02},{ms:03}"


def motion_layer(folder, frames, kind):
    """Animate clear technical particles, not substitute generated character art."""
    folder.mkdir(exist_ok=True)
    for n in range(frames):
        layer=Image.new("RGBA",(320,180))
        draw=ImageDraw.Draw(layer)
        for i in range(14 if kind=="physics" else 9):
            seed=(i*19)%47
            phase=(n/frames*1.28 + seed/47)%1
            x=round((160 if kind=="physics" else 79)+(seed-23)*.62+phase*(i%5-2)*5)
            y=round(115-(62+i%4*4)*phase)
            size=1+(i%3==0)
            alpha=round(145*min(1,phase*8,(1-phase)*4))
            draw.ellipse((x-size,y-size,x+size,y+size),fill=(150,237,250,alpha))
        layer.save(folder/f"{n:04}.png")


def make_cover():
    from PIL import features
    if not features.check_feature("raqm"):
        raise RuntimeError("Hindi cover requires shaping support")
    im=ImageOps.fit(Image.open(ART/"cover.jpg").convert("RGB"),(1280,720))
    font=ImageFont.truetype("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",108)
    shade=Image.new("RGBA",im.size)
    dr=ImageDraw.Draw(shade)
    for x in range(700):
        dr.line((x,0,x,720),fill=(7,16,24,max(0,216-x*216//700)))
    im=Image.alpha_composite(im.convert("RGBA"),shade)
    draw=ImageDraw.Draw(im)
    draw.text((70,225),"शरीर का",font=font,fill="#fff6de",stroke_width=2,stroke_fill="#080d16")
    draw.text((69,360),"AC",font=font,fill="#ffc764",stroke_width=2,stroke_fill="#080d16")
    im.convert("RGB").save(OUT/"cover_hi.jpg",quality=92,optimize=True)


def render(lang):
    OUT.mkdir(exist_ok=True)
    folder=AUDIO/lang
    info=json.loads((folder/"narration.json").read_text())
    if info["script_sha256"]!=DIGEST or info["voice"]!=TTS_VOICES[lang] or len(info["scenes"])!=len(SCENES):
        raise ValueError("Script/audio approval mismatch")
    work=Path("heat-work")
    work.mkdir(exist_ok=True)
    cuts=[]; ts=0; cues=[]; shotlist=[]
    for i,(scene,row) in enumerate(zip(SCENES,info["scenes"])):
        wav=folder/row["file"]
        with wave.open(str(wav),"rb") as f: dur=f.getnframes()/f.getframerate()
        if not 3.3<=dur<=49:
            raise ValueError("Scene duration outside acceptable range: "+scene["id"])
        approx_wpm=60*len(scene["hi"].split())/dur
        tempo=max(1.0,min(1.17,116/max(approx_wpm,1)))
        total=round(dur/tempo*FPS)+7
        # Three purposeful framings, using both art sources. Use confirmed sentence boundaries when available.
        refs=(0,1,0) if i in (0,2,6,10,11,13) else (1,0,1)
        if dur/tempo>20: refs=(*refs,1-refs[-1])
        cue_frames=[round(c["end"]/tempo*FPS) for c in row["cues"][:-1]]
        split=[0]
        for frac in ((.24,.49,.74) if len(refs)==4 else (.30,.64)):
            target=round(total*frac)
            viable=[x for x in cue_frames if abs(x-target)<=round(.8*FPS) and x>=split[-1]+2*FPS and x<=total-2*FPS]
            split.append(min(viable,key=lambda x:abs(x-target),default=target))
        split.append(total)
        ins=[]; graphs=[]; n_motion=0
        for j,ref in enumerate(refs):
            ins+=["-i",str(ART/f"{i:02}-{ref}.jpg")]
            amount=split[j+1]-split[j]
            start,end=((1.015,1.075),(1.09,1.023),(1.13,1.21),(1.12,1.07))[j]
            step=(end-start)/amount
            # Drift takes place within the frame. Alternate drift directions for wide and close angles.
            x="(iw-iw/zoom)*"+("(.36+.24*on/"+str(amount)+")" if i%2==0 else "(.64-.24*on/"+str(amount)+")")
            chain=f"[{j}:v]scale=2560:-1,zoompan=z='{start}+on*{step:.8f}':x='{x}':y='(ih-ih/zoom)*.47':d={amount}:s=1920x1080:fps={FPS},setsar=1,format=yuv420p"
            fx=scene["id"] in ("physics","humidity") and j==1
            graphs.append(chain+("[plate]" if fx else f"[v{j}]"))
            if fx:
                n_motion=amount
            shotlist.append({"id":scene["id"],"source":f"{i:02}-{ref}.jpg","start":round(ts+split[j]/FPS,3),"motion":"evaporation overlay" if fx else "camera"})
        ins+=["-i",str(wav)]
        if n_motion:
            loc=work/f"motion{i:02}"
            motion_layer(loc,n_motion,scene["id"])
            ins+=["-framerate",str(FPS),"-i",str(loc/"%04d.png")]
            graphs.extend([f"[{len(refs)+1}:v]scale=1920:1080:flags=bicubic[particles]","[plate][particles]overlay=shortest=1[v1]"])
        graphs.append("".join(f"[v{k}]" for k in range(len(refs)))+f"concat=n={len(refs)}:v=1:a=0[final]")
        path=work/f"cut{i:02}.mp4"
        ff(["-y","-filter_complex_threads","1"]+ins+["-filter_complex",";".join(graphs),"-map","[final]","-map",f"{len(refs)}:a","-t",str(total/FPS),"-af",f"atempo={tempo:.6f},apad",
            "-c:v","libx264","-threads","2","-preset","veryfast","-crf","20","-pix_fmt","yuv420p","-c:a","aac","-ar","48000","-b:a","160k",str(path)],timeout=260)
        cuts.append(f"file '{path.resolve()}'")
        for cue in row["cues"]: cues.append((ts+cue["start"]/tempo,ts+cue["end"]/tempo,cue["text"]))
        ts+=total/FPS
        print("Rendered",scene["id"],f"{dur:.1f}s",flush=True)
    if not 130<=ts<=430: raise RuntimeError("Long video duration outside editorial scope")
    srt=OUT/"captions_hi.srt"
    complete=all(row["cues"] for row in info["scenes"])
    if complete:
        srt.write_text("\n".join(f"{i}\n{timestamp(a)} --> {timestamp(b)}\n{s}\n" for i,(a,b,s) in enumerate(cues,1)))
    listing=work/"cuts.txt"
    listing.write_text("\n".join(cuts)+"\n")
    out=OUT/"hindi-ancient-heat.mp4"
    # Preserve cinematic framing; offer editable SRT rather than obscuring the art.
    ff(["-y","-f","concat","-safe","0","-i",str(listing),"-c:v","copy","-af","highpass=f=62,loudnorm=I=-16:TP=-1.5:LRA=8",
        "-ar","48000","-c:a","aac","-b:a","160k","-movflags","+faststart",str(out)],timeout=330)
    p=subprocess.run(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(out)],check=True,capture_output=True,text=True)
    media=json.loads(p.stdout)
    stream=next(x for x in media["streams"] if x["codec_type"]=="video")
    duration=float(media["format"]["duration"])
    assert (stream["width"],stream["height"])==(1920,1080) and abs(duration-ts)<2
    assert any(s["codec_type"]=="audio" for s in media["streams"])
    make_cover()
    sheet=Image.new("RGB",(1600,6*180))
    for i in range(len(SCENES)*2):
        im=ImageOps.fit(Image.open(ART/f"{i//2:02}-{i%2}.jpg"),(320,180))
        sheet.paste(im,((i%5)*320,(i//5)*180))
    sheet.save(OUT/"review-board.jpg",quality=92)
    report={"duration":duration,"title":STORY["title"][lang],"provider":info["provider"],"voice":info["voice"],"source_urls":STORY["sources"],"art_model":"FLUX.1 Schnell","shot_list":shotlist,"script_sha256":DIGEST,"media_sha256":hashlib.sha256(out.read_bytes()).hexdigest(),"aligned_srt":complete}
    (OUT/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(f"Verified Hindi 1080p draft: {duration:.1f}s, {len(shotlist)} cuts.",flush=True)


if __name__=="__main__":
    {"voice":voice,"image":image,"render":render}[sys.argv[1]](*sys.argv[2:])
