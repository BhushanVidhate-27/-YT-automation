"""Safe, local YouTube packaging for private documentary uploads.

No paid image generation, invented historical claims, clickbait, API-based A/B
testing or inferred rights. Source stills supply thumbnail illustrations; text
and layout are composited by Pillow. The pack is REVIEWABLE, not fact certified.
"""
import json
import math
import re
from pathlib import Path

from PIL import Image,ImageDraw,ImageFont,ImageOps

THUMB_SIZE=(1920,1080)
MOBILE_SIZE=(160,90)
MAX_THUMB_BYTES=2_000_000
FOOTER="Illustrations are artistic reconstructions. Historical claims and rights require review before public release."


def clean(text,limit=160):
    value=" ".join(str(text).split())
    return "".join(c for c in value if c.isprintable() and c not in "<>")[:limit].strip()


def _short_topic(topic):
    topic=clean(topic,100)
    topic=re.sub(r"^(?:the engineering behind|the history of|how|the rise and decline of)\s+",
                 "",topic,flags=re.I).strip()
    return topic or "History"


def titles(topic,lang):
    subject=_short_topic(topic)
    if lang=="hi":
        proposals=[f"{subject}: इतिहास की पूरी कहानी",
                   f"{subject} कैसे बदला? | इतिहास",
                   f"{subject}: अतीत को समझें"]
    else:
        proposals=[f"{subject}: A Historical Documentary",
                   f"How {subject} Shaped History",
                   f"Understanding {subject} | History Explained"]
    result=[]
    for proposal in proposals:
        value=clean(proposal,100)
        if len(value)>100: value=value[:97].rstrip()+"..."
        if len(value)<10:raise ValueError("YouTube title too short")
        result.append(value)
    return result


def chapters_from_durations(durations):
    """Timestamp boundaries must match actual measured narration scene durations."""
    if len(durations)<3:raise ValueError("Not enough scenes for chapters")
    total=sum(float(x) for x in durations)
    if total<35:raise ValueError("Video too short for automatic chapters")
    starts=[0.0]
    for seconds in durations[:-1]:starts.append(starts[-1]+float(seconds))
    desired=["Introduction","Origins","Developments","Turning Points","Consequences"]
    selected=[(0,"Introduction")]
    for k in range(1,min(5,int(total//10))):
        aim=total*k/5
        candidates=[(abs(starts[i]-aim),i) for i in range(1,len(starts))
                    if starts[i]-starts[selected[-1][0]]>=10
                    and total-starts[i]>=10]
        if not candidates:break
        i=min(candidates)[1]
        if starts[i]-starts[selected[-1][0]]>=10:
            selected.append((i,desired[k]))
    if len(selected)<3:raise ValueError("Could not find three valid chapter boundaries")
    rows=[{"seconds":int(starts[index]),"label":label} for index,label in selected]
    if any(b["seconds"]-a["seconds"]<10 for a,b in zip(rows,rows[1:])):
        raise ValueError("Chapters need >=10 second intervals")
    return rows


def timestamp(seconds):
    seconds=int(seconds)
    h,remainder=divmod(seconds,3600)
    m,s=divmod(remainder,60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def description(topic,lang,chapters,marker,credits=None,opening=None):
    subject=clean(topic,115)
    summary=(f"Explore {subject} through an original illustrated historical documentary. "
             "Discover the background, major developments and consequences."
             if lang=="en" else
             f"{subject} पर एक चित्रात्मक ऐतिहासिक डॉक्यूमेंट्री। "
             "घटनाओं की पृष्ठभूमि और उनके प्रभाव को समझें।")
    chapter_text="\n".join(timestamp(x["seconds"])+" "+x["label"] for x in chapters)
    text=(summary+"\n\nChapters:\n"+chapter_text+"\n\n"
          "This video uses stylized illustrations, narration and editorial reconstructions. "
          "It is not original archival footage.\n"
          +FOOTER+"\n\n#History #Documentary #Education\n\n"+marker)
    if credits:
        rows=[]
        for item in credits:
            attribution=clean(item.get("credit","Media contributor"),100)
            license_name=clean(item.get("license","License needs review"),75)
            url=str(item.get("source_url",""))
            if not url.startswith("https://"):
                raise ValueError("Media attribution lacks a source URL")
            rows.append(attribution+" ("+license_name+"): "+url)
        text+="\n\nMedia credits (review license terms):\n"+"\n".join(rows)
    if len(text.encode("utf-8"))>4500:
        raise ValueError("YouTube description exceeds safe byte budget, including image attributions")
    if opening:
        first_sentence = re.split(r"(?<=[.!?।])\s+", clean(opening, 600), maxsplit=1)[0]
        if 20 <= len(first_sentence) <= 210:
            with_hook = first_sentence + "\n\n" + text
            if len(with_hook.encode("utf-8")) <= 4500:
                return with_hook
    return text


def safe_metadata(topic,lang,chapters,marker,credits=None,opening=None):
    variants=titles(topic,lang)
    desc=description(topic,lang,chapters,marker,credits,opening)
    subject=_short_topic(topic)
    tags=list(dict.fromkeys([clean(x,60) for x in [
        subject,"history", "history documentary", "historical overview",
        "historical illustration", "history explained","educational documentary",
        "इतिहास" if lang=="hi" else "world history"]]))
    if len(",".join(tags))>500:raise ValueError("Video tags exceed 500 characters")
    return {"title":variants[0],"title_variants":variants,"description":desc,
            "tags":tags,"language":lang,
            "containsSyntheticMedia":True,
            "selfDeclaredMadeForKids":False,
            "privacyStatus":"private",
            "chapters":chapters,
            "editorial_reviewed":False,"rights_reviewed":False,
            "synthetic_reason":"Conservative disclosure for AI reconstructions; review in Studio",
            "thumbnail_reviewed":False}


def _font(size,lang="en"):
    normal=["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf"]
    hindi=list(Path("/usr/share/fonts/truetype/noto").glob("*Devanagari*Bold*.ttf"))
    hindi+=list(Path("/usr/share/fonts/truetype/noto").glob("*Devanagari*Regular*.ttf"))
    choices=([str(x) for x in hindi]+normal if lang=="hi" else normal)
    for name in choices:
        try:return ImageFont.truetype(name,size)
        except OSError:continue
    return ImageFont.load_default()


def _thumb_label(topic,variant,lang="en"):
    if lang=="hi":
        return ["इतिहास की कहानी","क्या हुआ?","अतीत को समझें"][variant]
    words=_short_topic(topic).split()
    if variant==0:return " ".join(words[:4]).upper()
    subject = " ".join(words[-2:]).upper()
    if variant==1:return (subject + " EXPLAINED").strip()
    return ("WHY " + subject + " MATTERED").strip()

def render_thumbnail(source,destination,topic,variant=0,lang='en'):
    """2-4 word hook at left; never add text to bottom-right timestamp area."""
    source=Path(source);destination=Path(destination)
    with Image.open(source) as pic:
        background=ImageOps.fit(pic.convert("RGB"),THUMB_SIZE,
                                method=Image.Resampling.LANCZOS)
    layer=Image.new("RGBA",THUMB_SIZE,(0,0,0,0))
    overlay=ImageDraw.Draw(layer,"RGBA")
    for i in range(1100):
        opacity=int(212*(1-i/1100)**1.3)
        overlay.line((i,0,i,1080),fill=(5,14,24,opacity))
    result=Image.alpha_composite(background.convert("RGBA"),layer)
    draw=ImageDraw.Draw(result)
    label=_thumb_label(topic,variant,lang)
    font=_font(112,lang)
    # Keep text to top/middle-left and well away from bottom-right badge.
    while draw.textbbox((0,0),label,font=font)[2]>800 and getattr(font,"size",18)>40:
        font=_font(font.size-4,lang)
    # Separate into no more than 2 words per line, up to 3 lines.
    parts=label.split()
    lines=[" ".join(parts[i:i+2]) for i in range(0,len(parts),2)][:3]
    y=255
    for line in lines:
        draw.text((150,y),line,font=font,fill=(255,245,213,255),
                  stroke_width=3,stroke_fill=(10,18,27,255))
        y+=140
    destination.parent.mkdir(parents=True,exist_ok=True)
    rgb=result.convert("RGB")
    rgb.save(destination,quality=88,optimize=True,subsampling=0)
    quality=88
    while destination.stat().st_size>MAX_THUMB_BYTES and quality>50:
        quality-=8
        rgb.save(destination,quality=quality,optimize=True)
    if destination.stat().st_size>MAX_THUMB_BYTES:
        raise ValueError("Thumbnail exceeds mobile-friendly file budget")
    with Image.open(destination) as image:
        if image.size!=THUMB_SIZE:raise ValueError("Thumbnail size mismatch")
    preview=destination.with_name(destination.stem+"_mobile.jpg")
    rgb.resize(MOBILE_SIZE,Image.Resampling.LANCZOS).save(preview,quality=84)
    return destination


def _portrait_thumbnail_label(base, label, lang):
    """Fit a short crop-safe hook while preserving the original approved artwork."""
    w, h = base.size
    draw = ImageDraw.Draw(base)
    words = label.split()
    layouts = [(label,)] + [(" ".join(words[:i]), " ".join(words[i:]))
                            for i in range(1, len(words))]
    stroke = max(3, round(w * .005))
    for size in range(round(w * .107), max(24, round(w * .055)) - 1, -2):
        font = _font(size, lang)
        fits = []
        for lines in layouts:
            boxes = [draw.textbbox((0, 0), line, font=font, stroke_width=stroke)
                     for line in lines]
            widths = [r - l for l, _, r, _ in boxes]
            heights = [b - t for _, t, _, b in boxes]
            gap = max(5, round(size * .18))
            height = sum(heights) + gap * (len(lines) - 1)
            if max(widths) <= w * .84 and height <= w * .225:
                fits.append(((len(lines), max(widths) - min(widths)),
                             lines, boxes, gap, height))
        if fits:
            _, lines, boxes, gap, height = min(fits, key=lambda item: item[0])
            break
    else:
        raise ValueError("Thumbnail label cannot fit legibly in the Shorts safe area")

    # Protect title legibility when a portrait preview is center-cropped.
    top = round((h - w) / 2 + w * .055)
    fade = round(w * .070)
    layer = Image.new("RGBA", base.size, (0, 0, 0, 0))
    shading = ImageDraw.Draw(layer)
    for y in range(max(0, top - fade), min(h, top + height + fade)):
        alpha = min(1, (y - top + fade) / fade, (top + height + fade - y) / fade)
        shading.line((0, y, w, y), fill=(8, 12, 18, round(185 * alpha)))
    result = Image.alpha_composite(base, layer)
    draw = ImageDraw.Draw(result)
    y = top
    for line, (left, upper, right, lower) in zip(lines, boxes):
        x = (w - (right - left)) / 2 - left
        draw.text((x, y - upper), line, font=font, fill=(255, 231, 96),
                  stroke_width=stroke, stroke_fill=(10, 12, 16))
        y += lower - upper + gap
    return result


def editorial_thumbnail(source,destination,label,lang="en",portrait=False):
    """Use approved original illustrations; no generated lettering or unrelated bait."""
    size=(720,1280) if portrait else THUMB_SIZE
    label=clean(label,70)
    if not 1<=len(label.split())<=4:raise ValueError("Thumbnail label must be one to four words")
    with Image.open(source) as im:
        from visual_prompting import frame_landscape
        base=frame_landscape(im,size).convert("RGBA")
    if portrait:
        base = _portrait_thumbnail_label(base, label, lang)
    else:
        w,h=size
        layer=Image.new("RGBA",size,(0,0,0,0))
        d=ImageDraw.Draw(layer)
        band=round(h*.24)
        for y in range(band):
            d.line((0,y,w,y),fill=(8,12,18,round(180*(1-y/band))))
        base=Image.alpha_composite(base,layer)
        d=ImageDraw.Draw(base)
        font=_font(round(w*.085),lang)
        stroke=max(3,round(w*.004))
        while getattr(font,"size",20)>28:
            box=d.textbbox((0,0),label,font=font,stroke_width=stroke)
            if box[2]-box[0]<=w*.88:break
            font=_font(font.size-3,lang)
        box=d.textbbox((0,0),label,font=font,stroke_width=stroke)
        if box[2]-box[0]>w*.9:raise ValueError("Thumbnail text cannot fit")
        d.text(((w-(box[2]-box[0]))/2-box[0],round(h*.045)-box[1]),label,font=font,fill=(255,222,28),stroke_width=stroke,stroke_fill=(12,12,12))
    dest=Path(destination)
    base.convert("RGB").save(dest,quality=93,optimize=True,subsampling=0)
    quality=93
    while dest.stat().st_size>MAX_THUMB_BYTES and quality>55:
        quality-=6
        base.convert("RGB").save(dest,quality=quality,optimize=True)
    if dest.stat().st_size>MAX_THUMB_BYTES:raise ValueError("Thumbnail byte budget exceeded")
    return dest


def create_pack(topic,images,english_durations,hindi_durations,out,credits=None,opening=None):
    """Called after script, imagery, actual per-language narration durations."""
    if not images:raise ValueError("Packaging requires source illustrations")
    out=Path(out)
    packages={}
    for lang,durations in [("en",english_durations),("hi",hindi_durations)]:
        if durations is None:
            continue
        chapters=chapters_from_durations(durations)
        payload=safe_metadata(topic,lang,chapters,"YT-AUTO-EPISODE:PRODUCTION_ID:"+lang,credits,
                              (opening or {}).get(lang))
        payload["marker_template"]=True
        payload["thumbnail_variants"]=[]
        for variant in range(3):
            image=images[min(len(images)-1,round(variant*(len(images)-1)/2))]
            path=out/f"thumbnail_{lang}_{variant+1}.jpg"
            render_thumbnail(image,path,topic,variant,lang)
            payload["thumbnail_variants"].append(path.name)
        path=out/f"packaging_{lang}.json"
        path.write_text(json.dumps(payload,indent=2,ensure_ascii=False),encoding="utf-8")
        packages[lang]=payload
    return packages


def replace_marker(text,production_id,lang):
    if not re.fullmatch(r"[A-Za-z0-9_-]+",production_id):
        raise ValueError("Invalid production ID")
    return text.replace("YT-AUTO-EPISODE:PRODUCTION_ID:"+lang,
                        "YT-AUTO-EPISODE:"+production_id+":"+lang)
