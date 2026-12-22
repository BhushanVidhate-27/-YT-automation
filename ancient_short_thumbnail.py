"""Rank approved Short artwork for a phone-sized thumbnail; never uploads."""
import json
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps, ImageStat

SIZE=(720,1280)
ROLES={"hook":3,"proof":2,"context":1,"spoiler":0}
MID=(.15,.12,.85,.88)


def bounds(raw):
    if not isinstance(raw,(list,tuple)) or len(raw)!=4 or any(type(v) not in {int,float} or not math.isfinite(v) for v in raw):
        raise ValueError("thumbnail subject box needs four finite normalized coordinates")
    x0,y0,x1,y1=raw
    if not (0<=x0<x1<=1 and 0<=y0<y1<=1 and x1-x0>=.12 and y1-y0>=.12):
        raise ValueError("thumbnail subject box is outside the image or too small")
    return tuple(raw)


def crop_box(size, box):
    """Try full-bleed 9:16 only if it keeps the complete checked focal box."""
    w,h=size
    ratio=SIZE[0]/SIZE[1]
    cw,ch=(h*ratio,h) if w/h>ratio else (w,w/ratio)
    left,top,right,bottom=(box[0]*w,box[1]*h,box[2]*w,box[3]*h)
    # Include padding around faces, hands and the prop that makes the hook.
    if right-left>cw*.90 or bottom-top>ch*.90:
        return None
    x0=min(w-cw,max(0.,(left+right-cw)/2))
    y0=min(h-ch,max(0.,(top+bottom-ch)/2))
    if left<x0 or top<y0 or right>x0+cw or bottom>y0+ch:
        return None
    return x0,y0,x0+cw,y0+ch


def phone_metrics(im,box):
    gray=im.convert("L").resize((96,96),Image.Resampling.LANCZOS)
    inner=tuple(round(x*96) for x in box)
    focus=gray.crop(inner)
    whole=ImageStat.Stat(gray)
    contrast=ImageStat.Stat(focus).stddev[0]
    # Penalize noisy backdrop rather than selecting whichever image is sharpest.
    edges=gray.filter(ImageFilter.FIND_EDGES).crop((1,1,95,95))
    x0,y0,x1,y1=inner
    outside=[value for i,value in enumerate(edges.tobytes())
             if not (x0<=i%94+1<x1 and y0<=i//94+1<y1)]
    busyness=(sum(outside)/len(outside)) if outside else 0.
    legibility=min(contrast/54,1)*.62+min(((x1-x0)*(y1-y0))/4900,1)*.30-min(busyness/50,1)*.08
    return {"subject_contrast":round(contrast,1),"background_detail":round(busyness,1),
            "mean_brightness":round(whole.mean[0],1),"visual_score":round(legibility,4),
            "readable":18<whole.mean[0]<240 and contrast>=9}


def assemble(im, box):
    frame=crop_box(im.size,box)
    if frame:
        return im.resize(SIZE,Image.Resampling.LANCZOS,box=frame),"full-bleed focal crop"
    back=ImageEnhance.Brightness(ImageOps.fit(im,SIZE).filter(ImageFilter.GaussianBlur(34))).enhance(.64)
    art=ImageOps.contain(im,SIZE,Image.Resampling.LANCZOS)
    back.paste(art,((SIZE[0]-art.width)//2,(SIZE[1]-art.height)//2))
    return back,"full scene retained; padded to portrait"


def checked_label(text):
    if not isinstance(text,str) or not text or text!=text.strip() or len(text)>40:
        raise ValueError("thumbnail label must have two or three short words")
    if any(not (c.isalpha() or c==" " or 0x900<=ord(c)<=0x97f or c in "?–-’':") for c in text):
        raise ValueError("thumbnail label should use plain readable words")
    words=text.split(" ")
    if len(words) not in {2,3} or any(not any(c.isalpha() for c in word) for word in words):
        raise ValueError("thumbnail label must have exactly two or three words")
    return text


def add_label(im, box, text):
    text=checked_label(text)
    source_crop=crop_box(im.size,box)
    poster,mode=assemble(im,box)
    w,h=SIZE
    if source_crop:
        x0,y0,x1,y1=source_crop
        subject=((box[0]*im.width-x0)*w/(x1-x0),(box[1]*im.height-y0)*h/(y1-y0),
                 (box[2]*im.width-x0)*w/(x1-x0),(box[3]*im.height-y0)*h/(y1-y0))
    else:
        work=ImageOps.contain(im,SIZE)
        x0,y0=(w-work.width)/2,(h-work.height)/2
        subject=tuple((x0 if i%2==0 else y0)+v*(work.width if i%2==0 else work.height)
                      for i,v in enumerate(box))
    devanagari=any(0x900<=ord(c)<=0x97f for c in text)
    path=("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf" if devanagari
          else "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf")
    draw=ImageDraw.Draw(poster)
    for size in range(82,37,-3):
        f=ImageFont.truetype(path,size)
        l,t,r,b=draw.textbbox((0,0),text,font=f)
        if r-l<=w-162:
            break
    else:
        raise ValueError("thumbnail label does not fit on a phone")
    width,height=r-l+60,b-t+38
    left=(w-width)//2
    def overlaps(rect):
        return (rect[0]<subject[2]+18 and rect[2]>subject[0]-18 and
                rect[1]<subject[3]+18 and rect[3]>subject[1]-18)
    for cy in (258,170,1040,1120):
        rect=(left,cy-height//2,left+width,cy+height//2)
        if not overlaps(rect):
            break
    else:
        # If the reviewer boxed most of the frame, give the text its own band.
        poster=Image.new("RGB",SIZE,"#1C2026")
        work=ImageOps.contain(im,(w,h-230),Image.Resampling.LANCZOS)
        poster.paste(work,((w-work.width)//2,190+(h-230-work.height)//2))
        draw=ImageDraw.Draw(poster)
        rect=(left,115-height//2,left+width,115+height//2)
        mode+="; dedicated label band"
    draw.rounded_rectangle(rect,24,fill="#1C2026")
    draw.text((rect[0]+30-l,rect[1]+19-t),text,font=f,fill="#FFF6D6")
    return poster,mode


def choose(beats, audit, work, out, *, label=None):
    if label is not None:
        checked_label(label)
    if len(beats)!=len(audit):
        raise ValueError("thumbnail art must match rendered beats")
    candidates=[]
    best=None
    for i,(b,t) in enumerate(zip(beats,audit),1):
        review=b.get("thumbnail",{})
        if not isinstance(review,dict):
            raise ValueError("thumbnail annotation must be an object")
        role=review.get("role","context")
        if role not in ROLES:
            raise ValueError("unknown thumbnail story role")
        if role=="spoiler":
            candidates.append({"beat":i,"role":role,"eligible":False})
            continue
        box=bounds(review.get("subject_box",MID))
        with Image.open(Path(work)/f"{i:02}.jpg") as src:
            im=src.convert("RGB")
        m=phone_metrics(im,box)
        crop=crop_box(im.size,box)
        cue={"beat":i,"role":role,"eligible":m["readable"],"subject_box":list(box),
             "annotated":bool(review),"can_crop_without_losing_subject":crop is not None,
             "suggested_video_frame_ms":t["start_ms"]+round(.4*(t["end_ms"]-t["start_ms"])),**m}
        candidates.append(cue)
        if m["readable"]:
            grade=(ROLES[role],m["visual_score"]+(.035 if crop else 0),-i)
            if best is None or grade>best[0]:
                best=(grade,i,box,cue)

    report={"status":"review_needed","candidates":candidates,"publish_allowed":False,
            "guidance":"Compare at phone size. The role is editorial guidance, not inferred CTR."}
    if best:
        _,i,box,cue=best
        with Image.open(Path(work)/f"{i:02}.jpg") as src:
            poster,mode=(add_label(src.convert("RGB"),box,label) if label is not None else assemble(src.convert("RGB"),box))
        poster.save(Path(out)/"thumbnail.jpg",quality=92,optimize=True)
        report["selection"]={**cue,"layout":mode,"asset":"thumbnail.jpg","label":label}
        report["status"]="suggested_thumbnail"
    (Path(out)/"thumbnail-report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    return report
