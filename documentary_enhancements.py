"""Prompt, quota fallback, Hindi translation and bilingual narration helpers."""
import asyncio
import json
import hashlib
import math
import os
import random
import re
import subprocess
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont
import production_standards as standards
import audio_engine

PALETTE = [(19, 31, 44), (28, 38, 50), (35, 42, 52), (21, 45, 51)]
ACCENT = (211, 166, 102)
STYLE = (
    "2D animated-history documentary storybook frame, carefully illustrated environment, "
    "expressive clean ink outlines, layered watercolor and flat cel shading, consistent "
    "limited palette of ochre, midnight teal, rust red and parchment gold, natural cinematic "
    "lighting, realistic historical props, visually readable composition, wide establishing shot, "
    "16:9 landscape, no writing, no lettering, no watermark, not a photograph, not 3D. "
)


def master_profile(topic, ask, out_dir):
    """Persist a text-only character bible, not imaginary model memory."""
    path = Path(out_dir) / "character_bible.json"
    stamp=Path(out_dir)/"character_bible.inputs.sha256"
    digest=hashlib.sha256(json.dumps([topic,standards.active_style_block()],ensure_ascii=False).encode("utf-8")).hexdigest()
    if path.exists() and stamp.exists() and stamp.read_text().strip()==digest:
        try:
            cached=json.loads(path.read_text(encoding="utf-8"))
            if isinstance(cached,dict) and len(str(cached.get("visual_description","")))>30:
                return cached
        except (ValueError,OSError,TypeError):
            pass
    prompt = (
        standards.director_rules() + " " +
        "Design one recurring 2D illustrated guide suitable for a history documentary about "
        + topic + ". This is a symbolic narrator, not a fabricated depiction of a named historical person. "
        "Specify age range, distinctive face shape, consistent hair, one historically neutral outfit, "
        "three recognizable colors, and visual style. Keep the character respectful and context appropriate. "
        'Return JSON only: {"name":"Guide","visual_description":"...","style_rules":"..."}'
    )
    data = ask(prompt)
    if not isinstance(data, dict) or len(data.get("visual_description", "")) < 30:
        raise ValueError("Invalid character bible")
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    stamp.write_text(digest,encoding="utf-8")
    return data


def plan_visuals(topic, scenes, character, ask, out_dir):
    from visual_prompting import DIRECTOR_RULES
    """Ask Mercury for actual cinematography prompts in small batches."""
    dest = Path(out_dir) / "visual_plan.json"
    stamp=Path(out_dir)/"visual_plan.inputs.sha256"
    digest=hashlib.sha256(json.dumps(
        [topic,scenes,character,standards.active_style_block(),os.getenv("EXPLAINER_MODE","false")],sort_keys=True,
        ensure_ascii=False).encode("utf-8")).hexdigest()
    if dest.exists() and stamp.exists() and stamp.read_text().strip()==digest:
        try:
            result=json.loads(dest.read_text(encoding="utf-8"))
            if isinstance(result,list) and len(result)==len(scenes):
                standards.validate_storyboard(result,len(scenes))
                return result
        except (ValueError,OSError,TypeError,KeyError):
            pass
    explainer=os.getenv("EXPLAINER_MODE","false").lower()=="true"
    partial=Path(out_dir)/"visual_plan.partial.json"
    visuals=[]
    if partial.exists():
        try:
            saved=json.loads(partial.read_text(encoding="utf-8"))
            if saved.get("digest")==digest and len(saved.get("items",[]))<=len(scenes):
                visuals=saved["items"]
        except (ValueError,OSError,TypeError):pass
    for start in range(0, len(scenes), 5):
        if start+len(scenes[start:start+5])<=len(visuals):continue
        if start!=len(visuals):raise ValueError("Misaligned partial visual plan")
        batch = scenes[start:start + 5]
        numbered = [{
            "index":start+i,
            "narration":text[:700],
            "previous_narration":scenes[start+i-1][-180:] if start+i>0 else "",
            "next_narration":scenes[start+i+1][:180] if start+i+1<len(scenes) else "",
            "act_progress_fraction":round((start+i+1)/len(scenes),3),
        } for i,text in enumerate(batch)]
        prompt = (
            "You are the storyboard director of an ORIGINAL 2D illustrated history documentary. "
            + standards.director_rules() + " "
            "Topic: " + topic + ". You are storyboarding a CAUSAL VISUAL ARGUMENT, "
            "not a random series of attractive portraits or generic scenery. "
            "For each indexed narration segment: choose ONE concrete object or person "
            "clearly implied by the spoken facts, ONE action that can actually be "
            "shown in one frame, and an environment that supports its time/place. "
            "Make the very next image advance the narration: use establishing shots "
            "for setting, tactile close-ups for mechanisms, maps for real geographic "
            "movement, and visibly different cause/consequence states when relevant. "
            "Connect consecutive scenes by recurring architectural forms, clothing, "
            "lighting and design motifs, but vary camera distance meaningfully. "
            "Include foreground, midground and background layers for 2.5D animation. "
            "Specify where the primary subject sits in frame, what their hands "
            "or tools are doing, and what historical detail must be visible. "
            "Do not invent named historical characters, unsupported machinery, "
            "battle scenes, flags, quotes, or specific year labels. "
            "Do not visually contradict the narration or pretend illustrations "
            "are actual historic photographs. Avoid repetitive central portraits "
            "and empty text cards. Use readable silhouette and simple ONE action. "
            "No writing, caption glyphs, logos or watermarks inside generated images. "
            "A recurring symbolic guide may appear in at most one scene per group of five. "
            "Character bible: " + character["visual_description"] + ". "
            "STYLE_BLOCK (mandatory for every provider, inserted unchanged by renderer): "
            + standards.active_style_block()
            + ' Return JSON ONLY: {"scenes":[{"index":0,"subject":"...",'
              '"single_action":"...",'
              '"prompt":"...","visual_kind":"environment",'
              '"shot_size":"wide","lighting":"golden hour"}]}. '
            "Match every index; do not include shell commands or CSS. Input: "
            + json.dumps(numbered, ensure_ascii=False)
        )
        if os.getenv("EXPLAINER_MODE","false").lower()=="true":
            prompt += " For this explainer use sparse original ink line illustrations, pale uncluttered backgrounds, a simple expressive recurring human figure, limited color accents and one clear visual idea per narrated sentence. Prefer causal diagrams and object closeups over scenic cinematic portraits. Keep adjacent illustrations visually connected."
        if explainer:
            prompt = ("Storyboard an original educational ink explainer. " + standards.director_rules() + " " + standards.active_style_block() + " Recurring character and object bible: " + character["visual_description"] + ". Topic: " + topic + ". For every index depict exactly the current narration, using preceding and following sentences only for continuity. Choose a concrete subject and visible action; retain recurring designs and spatial relationships. No text inside art. Return JSON with scenes: each has index, subject, single_action, prompt, visual_kind, shot_size, lighting. All input indices must be present. Input: " + json.dumps(numbered,ensure_ascii=False))
        prompt += " " + DIRECTOR_RULES
        by_index={}
        for attempt in range(4):
            missing=set(range(start,start+len(batch)))-set(by_index)
            if not missing:break
            try:
                data=ask(prompt+" Return only these missing indices: "+str(sorted(missing)))
                for v in data.get("scenes",[]):
                    if isinstance(v,dict) and str(v.get("index","")).isdigit() and int(v["index"]) in missing and (not explainer or (len(str(v.get("prompt","")).strip())>=35 and len(str(v.get("single_action","")).strip())>=8)):
                        by_index[int(v["index"])]=v
            except (RuntimeError,ValueError,requests.RequestException):continue
        if explainer and set(by_index)!=set(range(start,start+len(batch))):
            raise ValueError("Explainer storyboard batch is missing sentence beats; previous batches preserved")
        for offset, narration in enumerate(batch):
            idx = start + offset
            entry = by_index.get(idx, {})
            action = str(entry.get("single_action", "")).strip()
            if len(action)<8:
                action = narration[:140].strip() or "Historically grounded establishing moment"
            subject = str(entry.get("subject", "")).strip() or topic
            p = str(entry.get("prompt", "")).strip()
            if explainer and (len(p)<35 or len(str(entry.get("single_action","")).strip())<8):
                raise ValueError("Missing concrete explainer visual for sentence "+str(idx+1))
            if len(p)<35:
                p = "Depict "+subject+" performing one clear action: "+action
            # Style and action are injected by code, for every image backend.
            base = standards.active_style_block() + " SUBJECT: "+subject[:100]+". ONE ACTION: "+action[:160]+". "
            base += "SHOT: "+str(entry.get("shot_size","wide"))[:40]+". "
            base += "LIGHT: "+str(entry.get("lighting","natural"))[:80]+". "
            visuals.append({
                "index": idx + 1,
                "narration": narration,
                "subject": subject[:150],
                "single_action": action[:200],
                "shot_size": str(entry.get("shot_size","wide"))[:40],
                "image_prompt": (base+p)[:1900],
                "visual_kind": str(entry.get("visual_kind", "illustration")),
            })
        tmp=partial.with_suffix(".tmp")
        tmp.write_text(json.dumps({"digest":digest,"items":visuals},ensure_ascii=False),encoding="utf-8")
        tmp.replace(partial)
        import episode_checkpoint
        episode_checkpoint.flush()
    standards.validate_storyboard(visuals,len(scenes))
    dest.write_text(json.dumps(visuals, ensure_ascii=False, indent=2), encoding="utf-8")
    stamp.write_text(digest,encoding="utf-8")
    return visuals


def is_quota_response(response):
    """Only use fallback for quota/rate limits, not invalid authentication."""
    status = getattr(response, "status_code", 0)
    if status == 429:
        return True
    if status not in (400, 402, 403):
        return False
    try:
        details = json.dumps(response.json()).lower()
    except (ValueError, AttributeError):
        details = getattr(response, "text", "").lower()
    return any(word in details for word in ("quota", "neurons", "daily limit", "rate limit", "insufficient credits", "exceeded"))


def _font(size):
    for name in [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _wrap(text, width=38, max_lines=5):
    words = re.sub(r"\s+", " ", text).split()
    lines = []
    for word in words:
        if lines and len(lines[-1] + " " + word) <= width:
            lines[-1] += " " + word
        else:
            lines.append(word)
        if len(lines) > max_lines:
            return lines[:max_lines]
    return lines


def local_fallback_card(topic, narration, index, destination):
    """Honest attractive 2D motion-card fallback, NOT AI-generated video."""
    randomizer = random.Random(index * 1907)
    w, h = 1280, 720
    im = Image.new("RGB", (w, h), PALETTE[index % len(PALETTE)])
    d = ImageDraw.Draw(im, "RGBA")
    for layer in range(12):
        x = randomizer.randint(-150, 1200)
        y = randomizer.randint(210, 680)
        rw = randomizer.randint(170, 540)
        color = (98 + layer * 4, 91 + layer * 3, 70 + layer * 2, 35)
        d.ellipse((x, y, x + rw, y + rw // 3), fill=color)
    # Subtle map/chart motif, with an illustrated parchment window and travel path.
    d.rounded_rectangle((70, 105, 1210, 625), radius=26, fill=(238, 221, 183, 239))
    d.rounded_rectangle((89, 125, 1191, 605), radius=20, fill=(34, 49, 58, 255))
    points = [(160 + j * 185, 478 - int(50 * math.sin((index + j) * 0.9))) for j in range(6)]
    d.line(points, fill=ACCENT + (180,), width=7, joint="curve")
    for x, y in points:
        d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=ACCENT + (255,))
    d.text((150, 165), topic[:60].upper(), font=_font(29), fill=ACCENT)
    d.line((150, 220, 1100, 220), fill=ACCENT + (130,), width=2)
    for i, line in enumerate(_wrap(narration, 52, 4)):
        d.text((150, 270 + i * 46), line, font=_font(29), fill=(235, 227, 210))
    d.text((150, 560), "ILLUSTRATED HISTORY  /  SCENE %02d" % (index + 1),
           font=_font(20), fill=(191, 187, 176))
    Path(destination).parent.mkdir(parents=True, exist_ok=True)
    im.save(destination, quality=91)
    return Path(destination)


def translate_scenes(scenes, ask, out_dir):
    """Save every validated translation, retry only omitted or invalid indices."""
    dest=Path(out_dir)/"hindi_scenes.json"
    stamp=Path(out_dir)/"hindi_scenes.inputs.sha256"
    partial=Path(out_dir)/"hindi_scenes.partial.json"
    digest=hashlib.sha256(json.dumps(scenes,ensure_ascii=False).encode("utf-8")).hexdigest()
    def valid(value):
        return isinstance(value,str) and bool(re.search("[\\u0900-\\u097f]",value))
    if dest.exists() and stamp.exists() and stamp.read_text().strip()==digest:
        data=json.loads(dest.read_text(encoding="utf-8"))
        if len(data)==len(scenes) and all(valid(v) for v in data):return data
    translated={}
    if partial.exists():
        try:
            saved=json.loads(partial.read_text(encoding="utf-8"))
            if saved.get("digest")==digest:
                translated={int(k):v for k,v in saved["items"].items() if k.isdigit() and 0<=int(k)<len(scenes) and valid(v)}
        except (ValueError,OSError,KeyError,TypeError):pass
    def save():
        tmp=partial.with_suffix(".tmp")
        tmp.write_text(json.dumps({"digest":digest,"items":translated},ensure_ascii=False),encoding="utf-8")
        tmp.replace(partial)
        import episode_checkpoint
        episode_checkpoint.flush()
    def request(indices):
        items=[{"index":n,"text":scenes[n]} for n in indices]
        prompt=("Translate each English documentary narration into natural spoken Hindi in Devanagari. Keep historical facts, names and nuance exactly the same. No new claims, headings or explanations. Preserve every index. Return JSON with one item for each original index: "
                '{"items":[{"index":0,"hindi":"..."}]}. Source: '+json.dumps(items,ensure_ascii=False))
        try:
            data=ask(prompt)
        except (RuntimeError,ValueError,requests.RequestException) as exc:
            print("Translation request failed:",type(exc).__name__,flush=True)
            return
        if not isinstance(data,dict) or not isinstance(data.get("items"),list):return
        for row in data["items"]:
            if not isinstance(row,dict):continue
            idx=row.get("index")
            if isinstance(idx,str) and idx.isdigit():idx=int(idx)
            if type(idx) is int and idx in indices and valid(row.get("hindi")):
                translated[idx]=row["hindi"].strip()
        save()
    for start in range(0,len(scenes),4):
        missing=[n for n in range(start,min(start+4,len(scenes))) if n not in translated]
        if missing:request(missing)
        for n in missing:
            for attempt in range(4):
                if n in translated:break
                request([n])
            if n not in translated:raise ValueError("Missing or invalid Hindi translation for scene "+str(n)+"; partial checkpoint saved")
        print("Hindi translation",len(translated),"/",len(scenes),flush=True)
    result=[translated[n] for n in range(len(scenes))]
    dest.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    stamp.write_text(digest,encoding="utf-8")
    import episode_checkpoint
    episode_checkpoint.flush(force=True)
    return result


async def _synthesize_hindi(text, filename, capture_words=False):
    import edge_tts
    kwargs={"voice":os.getenv("HINDI_VOICE","hi-IN-SwaraNeural"),
            "rate":os.getenv("HINDI_SPEECH_RATE","+0%")}
    if not capture_words:
        await edge_tts.Communicate(text,**kwargs).save(str(filename))
        return
    try:
        synth=edge_tts.Communicate(text,boundary="WordBoundary",**kwargs)
    except TypeError:
        # Older Edge TTS versions expose word boundaries without this argument.
        synth=edge_tts.Communicate(text,**kwargs)
    import speech_timing
    words=[]
    with open(filename,"wb") as stream:
        async for event in synth.stream():
            if event.get("type")=="audio":
                stream.write(event["data"])
            else:
                word=speech_timing.edge_word(event)
                if word:
                    words.append(word)
    Path(filename).with_suffix(".timing.json").write_text(
        json.dumps(words,ensure_ascii=False),encoding="utf-8")


def hindi_audio(scenes, out_dir):
    """Edge TTS is an online, unofficial dependency. Failure is explicit."""
    path = Path(out_dir) / "narration_hi.mp3"
    if not path.exists() or path.stat().st_size < 1000:
        asyncio.run(_synthesize_hindi(" ".join(scenes), path))
    if path.stat().st_size < 1000:
        raise RuntimeError("Hindi TTS returned empty audio")
    return path



def hindi_audio_with_durations(scenes,work_dir,out_dir,capture_words=False):
    """Generate separately timed Hindi phrases and concatenate without guessing length.

    Edge TTS offers no supported request-stitching parameters. Same speaker and
    settings are used across all segments; timestamps are utterance-level, not
    word-level alignment.
    """
    work_dir=Path(work_dir)
    out_dir=Path(out_dir)
    work_dir.mkdir(parents=True,exist_ok=True)
    out_dir.mkdir(parents=True,exist_ok=True)
    speaker=os.getenv("HINDI_VOICE","hi-IN-SwaraNeural")
    speed=os.getenv("HINDI_SPEECH_RATE","+0%")
    match=re.fullmatch(r"([+-]?)(\d+)%",speed)
    if match and int(match.group(2))>20:
        raise ValueError("Hindi TTS rate must be between -20% and +20%")
    if not scenes:raise ValueError("No Hindi scenes")
    files=[];durations=[]
    for i,scene in enumerate(scenes):
        dest=work_dir/("audio_hi_%03d.mp3"%i)
        key=audio_engine.fingerprint(scene,"edge-tts",speaker,{"rate":speed})
        timing_path=dest.with_suffix(".timing.json")
        if not audio_engine.cached_audio(dest,key) or (capture_words and not timing_path.exists()):
            # Retry only transient errors; if the unofficial endpoint fails,
            # fail clearly instead of silently emitting an English-only episode.
            for attempt in range(3):
                try:
                    if capture_words:
                        asyncio.run(_synthesize_hindi(scene,dest,capture_words=True))
                    else:
                        asyncio.run(_synthesize_hindi(scene,dest))
                    if dest.stat().st_size<1000:
                        raise RuntimeError("Empty Hindi narration")
                    audio_engine.mark_cached(dest,key,"edge-tts",speaker)
                    break
                except Exception as error:
                    if attempt==2:
                        raise RuntimeError("Hindi TTS failed for scene "+str(i+1)) from error
                    import time
                    time.sleep(2**attempt)
        import episode_checkpoint
        episode_checkpoint.flush()
        files.append(dest)
        durations.append(media_duration(dest))
        print("Hindi narration",i+1,"/",len(scenes),flush=True)
    if os.getenv("EXPLAINER_MODE","false").lower()=="true":
        # Put a measured 300 ms pause after each Hindi sentence without changing TTS cache.
        padded=[]
        for i,file in enumerate(files):
            dest=work_dir/("explainer_hi_%03d.wav"%i)
            subprocess.run(["ffmpeg","-v","error","-y","-i",str(file),"-af","apad=pad_dur=0.30","-ar","24000","-ac","1",str(dest)],check=True,timeout=60)
            padded.append(dest)
        durations=[media_duration(file) for file in padded]
        files=padded
    playlist=work_dir/"hindi_concat.txt"
    playlist.write_text("".join("file '"+file.name+"'\n" for file in files),
                        encoding="utf-8")
    target=out_dir/"narration_hi.mp3"
    subprocess.run(["ffmpeg","-hide_banner","-loglevel","error","-y",
        "-f","concat","-safe","0","-i",str(playlist),
        "-c:a","libmp3lame","-q:a","2",str(target)],
        check=True,timeout=900)
    if target.stat().st_size<1000:
        raise RuntimeError("Hindi combined narration missing")
    # Make scene durations sum to the actual encoded final track (tiny MP3 padding
    # differences), without discarding per-scene measured segment proportions.
    actual=media_duration(target)
    scale=actual/sum(durations)
    durations=[seconds*scale for seconds in durations]
    if capture_words:
        import speech_timing
        words=[]
        offset=0.0
        for file,seconds in zip(files,durations):
            rows=json.loads(file.with_suffix(".timing.json").read_text(encoding="utf-8"))
            words.extend(speech_timing.shift_events(rows,offset,offset+seconds,scale))
            offset+=seconds
        speech_timing.save(out_dir/"speech_timing_hi.json",words,speech_timing.hindi_visemes(words),
                           "edge TTS word boundaries + eSpeak Hindi predicted phonemes",actual)
    return target,durations


def media_duration(path):
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True)
    return float(res.stdout.strip())


def allocate_durations(texts, duration):
    """Approximate Hindi scene timing when word alignment is unavailable."""
    weights = [max(1, len(text)) for text in texts]
    total = sum(weights)
    return [duration * x / total for x in weights]
