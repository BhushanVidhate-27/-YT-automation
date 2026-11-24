"""Small original 2D physical interaction library for the 720p stickman stage.

The same contact coordinate drives the actor hand and the moving prop.
The distant generated illustration is still a static set, not a native video.
"""
import math
import re
from PIL import ImageDraw, ImageFont

KINDS=("none","open_door","pull_lever","pull_rope","open_chest")


def interaction_for(shot):
    requested=shot.get("interaction","none")
    return requested if requested in KINDS else "none"


def progress(frame,count,beat=0):
    if beat:
        return 1.0
    t=min(1.0,max(0.0,(frame/max(1,count-1)-.12)/.64))
    return t*t*(3-2*t)


def contact(kind,p):
    """Contact in native 360x540 character coordinates."""
    if kind=="open_door":
        return round(286+55*p),167
    if kind=="pull_lever":
        return round(286+38*p),round(167+65*p)
    if kind=="pull_rope":
        return 286,round(167+95*p)
    if kind=="open_chest":
        return round(286+30*p),round(167-75*p)
    return None


def world_contact(kind,p):
    x,y=contact(kind,p)
    # 1280x720 video, character scale .4, x=28, y=494; stage at half res.
    return round((28+.4*x)/2),round((494+.4*y)/2)


def draw_prop(image,kind,p):
    """Draw a foreground object with a physically attached moving handle."""
    if kind not in KINDS or kind=="none":
        return image
    d=ImageDraw.Draw(image)
    sx=image.width/640
    sy=image.height/360
    def box(*coords):
        return tuple(round(v*(sx if i%2==0 else sy)) for i,v in enumerate(coords))
    def line(coords,fill,width=3):
        d.line(box(*coords),fill=fill,width=max(1,round(width*sx)))
    ink=(39,35,32,255)
    wood=(153,108,72,255)
    brass=(222,176,81,255)
    x,y=world_contact(kind,p)
    if kind=="open_door":
        d.rectangle(box(67,220,138,345),fill=(45,43,48,245),outline=ink,width=3)
        d.polygon([box(x-4,220+8*p),box(138,220),box(138,345),box(x-4,345-12*p)],
                  fill=wood,outline=ink)
        line((x-1,227+8*p,x-1,338-12*p),ink,2)
        d.ellipse(box(x-4,y-4,x+4,y+4),fill=brass,outline=ink)
    elif kind=="pull_lever":
        d.rounded_rectangle(box(66,315,125,347),radius=5,fill=(91,92,98,255),outline=ink,width=2)
        line((100,320,x,y),ink,7)
        d.ellipse(box(x-5,y-5,x+5,y+5),fill=brass,outline=ink)
    elif kind=="pull_rope":
        d.ellipse(box(63,205,85,227),fill=wood,outline=ink,width=2)
        line((x,y,74,216,112,216,112,300-18*p),(202,158,87,255),5)
        d.rounded_rectangle(box(99,300-18*p,125,330-18*p),radius=3,fill=wood,outline=ink,width=2)
    elif kind=="open_chest":
        d.rounded_rectangle(box(67,280,136,337),radius=5,fill=wood,outline=ink,width=3)
        d.polygon([box(136,280),box(136,269),box(x,y),box(x-3,y+7)],fill=(185,139,89,255),outline=ink)
        d.rectangle(box(96,285,109,299),fill=brass,outline=ink)
        if p>.55:
            d.ellipse(box(104,277,117,283),fill=(249,218,120,255))
    return image


def emphasis_for(shot):
    """Only display short, literal narration excerpts, not invented text."""
    if shot.get("language")!="en" or shot.get("beat",0)!=0:
        return ""
    text=" ".join(str(shot.get("caption_emphasis","")).split()[:5])[:48]
    if not text or not re.fullmatch(r"[\w ,.!?'-]+",text):
        return ""
    narration=" ".join(str(shot.get("narration","")).split()).casefold()
    return text if text.casefold() in narration else ""


def draw_emphasis(image,text,frame,fps=12):
    if not text or frame>=round(2.2*fps):
        return image
    d=ImageDraw.Draw(image)
    try:
        font=ImageFont.truetype("DejaVuSans-Bold.ttf",max(14,round(image.height*.047)))
    except OSError:
        font=ImageFont.load_default()
    text=text.upper()
    left,top,right,bottom=d.textbbox((0,0),text,font=font)
    w=right-left
    x=(image.width-w)//2
    y=round(image.height*.13)
    d.rounded_rectangle((x-12,y-8,x+w+12,y+bottom-top+12),radius=7,fill=(24,23,26,225))
    d.text((x-left,y-top),text,font=font,fill=(255,215,110,255))
    return image
