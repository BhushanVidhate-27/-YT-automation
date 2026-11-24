"""Original opaque, layered animated 2D sets. CPU-only, no still-image slides.

Every frame reconstructs distant geometry, moving midground objects and
foreground. The limited set vocabulary is intentionally reported.
"""
import math
import random
from PIL import Image, ImageDraw

SETS=("forest","water","city","cave","interior","desert","mountains","space")
PALETTES={
    "minimal-ink":("#e8d7b9","#c1b295","#8c927e","#555f52","#343e37","#c58243"),
    "survival-noir":("#303b4e","#46546b","#39485b","#253142","#192535","#e2a653"),
    "meme-adventure":("#f3d8a8","#a5c6b6","#759b9a","#567974","#354f54","#ef8859"),
}


def choose_set(shot):
    requested=shot.get("stage_set")
    if requested in SETS:
        return requested
    text=" ".join(str(shot.get(k,"")) for k in ("environment","subject","single_action")).lower()
    for kind,words in (
        ("space",("planet","space","orbit","rocket")),
        ("cave",("cave","tunnel","underground","cavern")),
        ("water",("ocean","river","sea","ship","lake")),
        ("forest",("forest","jungle","trees","woodland")),
        ("city",("city","street","town","village")),
        ("desert",("desert","sand","dune")),
        ("mountains",("mountain","snow","cliff","peak")),
        ("interior",("room","door","castle","house","hall","chest"))):
        if any(w in text for w in words):
            return kind
    return "interior"


def frame(shot, seconds, size=(640,360)):
    kind=choose_set(shot)
    pal=PALETTES.get(shot.get("style_id"),PALETTES["minimal-ink"])
    sky,far,mid,near,ink,accent=pal
    rng=random.Random(int(shot.get("source_scene",0))+191)
    w,h=size
    image=Image.new("RGBA",(640,360),sky)
    d=ImageDraw.Draw(image)
    t=float(seconds)
    phase=t*math.tau/5
    # Depth-dependent drift, kept within the same location across camera cuts.
    offset=round(5*math.sin(phase))
    if kind in ("forest","desert","mountains","water"):
        d.ellipse((460+offset,36,519+offset,95),fill=accent)
        for i in range(4):
            x=(i*198+int(t*7))%780-100
            d.ellipse((x,36+i*12,x+110,61+i*12),fill=far)
        for layer,col in ((0,far),(1,mid)):
            points=[(-20,260)]
            for x in range(-20,680,50):
                peak=45+layer*20+rng.randrange(20,85)
                points.append((x+offset*(layer+1),230-peak))
            points.extend([(680,275),(-20,275)])
            d.polygon(points,fill=col)
    if kind=="forest":
        for i in range(9):
            x=42+i*76+offset*(1+i%2)
            base=270+i%3*8
            height=95+rng.randrange(30,85)
            sway=round(9*math.sin(phase+i))
            d.line((x,base,x+sway,base-height),fill=ink,width=7)
            d.polygon([(x+sway,base-height-34),(x-37+sway,base-height+65),
                       (x+39+sway,base-height+65)],fill=near)
    elif kind=="water":
        d.rectangle((0,190,640,302),fill=mid)
        for y in range(198,302,11):
            points=[(x,y+round(4*math.sin(x/22+t*3+y))) for x in range(0,641,8)]
            d.line(points,fill=far,width=2)
        x=380+round(48*math.sin(phase/2))
        y=226+round(5*math.sin(phase*2))
        d.polygon([(x-28,y),(x+38,y),(x+21,y+13),(x-15,y+13)],fill=ink)
        d.polygon([(x,y-54),(x,y-4),(x+32,y-4)],fill=accent)
    elif kind=="city":
        for i in range(8):
            x=i*87-12
            height=70+rng.randrange(0,100)
            d.rectangle((x,270-height,x+75,270),fill=mid if i%2 else far,outline=ink,width=2)
            for yy in range(285-height,258,22):
                for xx in (x+15,x+44):
                    d.rectangle((xx,yy,xx+12,yy+13),fill=accent if (int(t*1.2)+i+yy)%4==0 else near)
        for i in range(3):
            x=(int(t*(28+i*7))+i*200)%760-60
            d.rounded_rectangle((x,273,x+48,289),radius=5,fill=accent)
            for xx in (x+8,x+36):
                d.ellipse((xx,284,xx+9,293),fill=ink)
    elif kind in ("cave","interior"):
        d.rectangle((0,0,640,275),fill=mid)
        for i in range(6):
            x=i*128-60
            d.arc((x,28,x+112,292),180,360,fill=far,width=13)
            d.rectangle((x+4,153,x+15,278),fill=far)
        if kind=="cave":
            for i in range(12):
                x=i*60
                d.polygon([(x-22,0),(x+16,0),(x,48+rng.randrange(70))],fill=ink)
            # Flowing water in the cave floor; torchlight flickers independently.
            for x in range(0,640,18):
                y=265+round(5*math.sin(x/23+t*4))
                d.line((x,y,x+12,y+2),fill=accent,width=2)
        else:
            for i in range(3):
                x=320+i*110
                d.rectangle((x,65,x+52,172),fill=ink)
                d.polygon([(x+5,72),(x+47,72),(x+47,165),(x+5,165)],fill=far)
                swing=round(9*math.sin(phase+i))
                d.polygon([(x,65),(x+20+swing,65),(x+15-swing,172),(x,172)],fill=near)
        for x in (250,560):
            flicker=round(7*math.sin(t*17+x))
            d.line((x,190,x,224),fill=ink,width=6)
            d.polygon([(x-10,189),(x+flicker,163),(x+10,189)],fill=accent)
    elif kind=="space":
        for i in range(45):
            x=(rng.randrange(640)+int(t*3))%640
            y=rng.randrange(270)
            r=1+(i+int(t*2))%3
            d.ellipse((x,y,x+r,y+r),fill=far)
        x=420+round(24*math.sin(phase/2))
        d.ellipse((x-64,38,x+64,166),fill=mid,outline=accent,width=3)
        d.arc((x-100,75,x+100,131),0,360,fill=far,width=4)
        x2=(int(t*20)+270)%700-30
        d.polygon([(x2,205),(x2+29,216),(x2,227),(x2+6,216)],fill=accent)
    elif kind in ("desert","mountains"):
        for i in range(5):
            x=90+i*130
            if kind=="desert":
                d.arc((x-100+offset,194,x+110+offset,315),185,350,fill=near,width=6)
                for j in range(3):
                    xx=(x+j*17+int(t*24))%640
                    d.line((xx,245+j*9,xx+22,245+j*9),fill=accent,width=2)
            else:
                d.polygon([(x-90,250),(x,90),(x+90,250)],fill=near)
                d.polygon([(x-25,135),(x,90),(x+25,135),(x,125)],fill=far)
                xx=(x+int(t*14))%640
                d.ellipse((xx,40+i*22,xx+5,45+i*22),fill=sky)
    d.rectangle((0,300,640,360),fill=near)
    for i in range(13):
        x=(i*54+offset*3)%660-10
        d.line((x,342,x+18,338),fill=mid,width=2)
    return image if size==(640,360) else image.resize(size,Image.Resampling.LANCZOS)


def verified(shot):
    # Compare only the scene layer, with no actor, particles or captions.
    a=frame(shot,0)
    b=frame(shot,1.1)
    from PIL import ImageChops
    return ImageChops.difference(a.convert("RGB"),b.convert("RGB")).getbbox() is not None
