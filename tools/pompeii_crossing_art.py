"""Original, deterministic 2D art for the Pompeii crossing explainer."""
from functools import lru_cache
from math import cos, pi, sin
from random import Random
from PIL import Image, ImageDraw

W,H=720,1280
ROAD="#263c4b"; INK="#132329"; OCHRE="#f4c276"; PALE="#d9c9a5"

def mix(a,b,t):
    return tuple(round(x+(y-x)*t) for x,y in zip(a,b))

@lru_cache(maxsize=8)
def background(family):
    i=Image.new("RGB",(W,H))
    d=ImageDraw.Draw(i)
    tops=[(32,77,90),(49,52,63),(66,50,43),(36,58,69),(45,55,60)]
    for y in range(H):
        t=min(1,y/1120)
        d.line((0,y,W,y),fill=mix(tops[family],(13,24,32),t))
    rng=Random(812+family)
    for _ in range(3600):
        x,y=rng.randrange(W),rng.randrange(H)
        c=i.getpixel((x,y))
        d.point((x,y),fill=mix(c,(194,173,144),rng.uniform(0,.17)))
    return i

def stone(d,x,y,w,h,lit=False):
    q=[(x-w*.47,y-h*.29),(x-w*.26,y-h*.49),(x+w*.27,y-h*.50),
       (x+w*.48,y-h*.28),(x+w*.48,y+h*.21),(x+w*.27,y+h*.43),
       (x-w*.29,y+h*.46),(x-w*.48,y+h*.23)]
    d.polygon([(a+5,b+12) for a,b in q],fill="#14232c")
    d.polygon([(a,b+6) for a,b in q],fill="#756858",outline=INK,width=3)
    d.polygon(q,fill="#cdb68b" if lit else "#ac9b7b",outline=INK,width=2)
    d.line(q[:4],fill="#f8d69f" if lit else "#d8c3a0",width=3)
    d.line((x-w*.28,y+h*.22,x-w*.09,y+h*.16,x+w*.08,y+h*.24),fill="#7d715d",width=2)
    d.line((x+w*.03,y-h*.30,x+w*.21,y-h*.23),fill="#e3c194",width=2)

def glint(d,x,y,w,phase,col="#71b1ac"):
    a=(sin(phase)+1)*.5
    w=w*(.7+a*.3)
    d.arc((x-w,y-4,x+w,y+8),195,340,fill=col,width=2)

def walker(d,x,y,p,s=.8):
    def pt(a,b):return (x+a*s,y+b*s)
    d.ellipse((*pt(-44,-16),*pt(49,22)),fill="#24292b")
    stride=sin(p*10*pi)*21
    d.line((pt(-12,-38),pt(-15+stride,0)),fill="#d49970",width=round(12*s))
    d.line((pt(13,-38),pt(16-stride,0)),fill="#e7ad82",width=round(13*s))
    for n in (-15+stride,16-stride):
        d.line((pt(n-6,0),pt(n+11,0)),fill="#433830",width=round(7*s))
    d.polygon([pt(-24,-116),pt(19,-115),pt(30,-43),pt(-27,-37)],fill="#a75446",outline=INK,width=3)
    d.polygon([pt(-24,-114),pt(-8,-114),pt(-11,-42),pt(-27,-37)],fill="#d78659")
    d.line((pt(-26,-83),pt(0,-72),pt(25,-83)),fill="#e1b278",width=round(5*s))
    d.line((pt(17,-102),pt(30,-75),pt(37+stride*.45,-89)),fill="#cf976d",width=round(9*s))
    d.ellipse((*pt(-17,-157),*pt(20,-115)),fill="#e0a579",outline=INK,width=2)
    d.pieslice((*pt(-18,-160),*pt(20,-120)),175,360,fill="#48332c")
    d.line((pt(9,-136),pt(14,-135)),fill=INK,width=2)

def overhead(i,p):
    im=background(i).copy()
    d=ImageDraw.Draw(im)
    d.rounded_rectangle((25,132,695,945),radius=28,fill="#181e23")
    d.rectangle((58,170,662,916),fill=ROAD)
    for x in (58,635):
        d.rectangle((x,161,x+27,925),fill="#876b57")
        for y in range(178,922,40):
            d.line((x+2,y,x+25,y),fill="#594a40",width=2)
    rng=Random(558)
    for y in range(190,910,32):
        for x in range(96,628,39):
            yy=y+rng.randrange(-8,8);xx=x+rng.randrange(-8,8)
            d.arc((xx-10,yy-5,xx+22,yy+8),180,315,fill="#405467",width=2)
    # Longitudinal wheel lanes lie in the OPEN spaces between stones.
    for x in (244,478):
        for off in (-7,7):
            d.line((x+off,187,x+off,900),fill="#192d38",width=4)
        if i in (1,3,4):
            for y in range(220+int((p*60)%35),893,38):
                d.line((x,y,x,y+13),fill="#577b7b",width=2)
    for x in (126,361,595):
        stone(d,x,526,122,170,lit=i in (1,2))
    for k in range(14):
        x=100+k*39%514;y=240+(k*89)%628
        if 420<y<630:continue
        glint(d,x,y,12,k+p*12,col="#648c93")
    return im

def wheel(d,x,y,r,angle):
    d.ellipse((x-r+4,y-r+11,x+r+4,y+r+11),fill="#131c20")
    d.ellipse((x-r,y-r,x+r,y+r),fill="#654932",outline="#211e1c",width=5)
    d.ellipse((x-r+7,y-r+7,x+r-7,y+r-7),fill="#263539",outline="#d29864",width=4)
    for k in range(8):
        a=angle+k*pi/4
        d.line((x,y,x+(r-9)*cos(a),y+(r-9)*sin(a)),fill="#db9c61",width=4)
    d.ellipse((x-6,y-6,x+6,y+6),fill="#ead1a0",outline=INK,width=2)

def cart(d,y,p):
    x1,x2=244,478
    d.rounded_rectangle((266,y-79,456,y+88),radius=15,fill="#17242c")
    d.line((x1,y,x2,y),fill="#63503b",width=14)
    d.rounded_rectangle((277,y-82,445,y+74),radius=13,fill="#745038",outline=INK,width=4)
    for x in range(291,445,28):
        d.line((x,y-72,x,y+61),fill="#a67551",width=3)
    d.line((289,y-56,434,y-56),fill="#edb97d",width=5)
    d.line((289,y+51,434,y+51),fill="#af7956",width=5)
    d.line((320,y-77,316,y-139),fill="#d8a778",width=8)
    d.line((401,y-77,405,y-139),fill="#d8a778",width=8)
    for x in (x1,x2):
        wheel(d,x,y,34,15*p)

def flooded(p):
    im=background(0).copy()
    d=ImageDraw.Draw(im)
    # Perspective street and terracotta facades.
    d.polygon([(40,875),(316,333),(404,333),(686,875)],fill="#325761")
    for left in (True,False):
        def X(x):return x if left else W-x
        def poly(points,c):d.polygon([(X(x),y) for x,y in points],fill=c)
        poly([(0,175),(297,345),(298,438),(0,805)],"#573f39" if left else "#614846")
        poly([(0,175),(297,345),(297,371),(0,264)],"#c18563")
        poly([(0,519),(294,415),(316,335),(38,877),(0,878)],"#a78e75")
        for x,y,w,h in ((37,302,80,121),(142,351,52,81),(214,374,33,52)):
            d.polygon([(X(x),y),(X(x+w),y+35),(X(x+w),y+h),(X(x),y+h+25)],fill="#20343f")
            d.line((X(x),y,X(x+w),y+35),fill="#d9a478",width=4)
    d.polygon([(287,340),(346,240),(406,343)],fill="#a77658")
    d.rectangle((334,284,388,389),fill="#684d44")
    d.ellipse((28,567,694,896),fill="#315966")
    for k in range(44):
        t=(k*.071+p*.19)%1
        x=92+((k*87)%531); y=585+t*315
        w=5+t*31
        glint(d,x,y,w,k+p*16,col="#78aca4" if k%4 else "#d3a27e")
    for j,x in enumerate((122,360,593)):
        stone(d,x,730+abs(1-j)*15,145,69,lit=True)
    for k in range(91):
        x=(k*71+int(17*p))%760-25;y=(k*103+int(p*710))%950
        if y<925:d.line((x,y,x-8,y+21),fill="#7a9698" if k%6==0 else "#4c6f77",width=1)
    for k in range(8):
        x=107+k*74;y=765+(k*11%85)
        r=3+((p*22+k)%13)
        d.arc((x-r,y-r*.32,x+r,y+r*.32),20,328,fill="#8bb5af",width=2)
    return im

def pedestrian(p):
    im=overhead(2,p)
    d=ImageDraw.Draw(im)
    x=108+504*p
    # The bounce and increasing x read as one person actually crossing the street.
    y=536-17*abs(sin(p*4*pi))
    for j in range(3):
        glint(d,145+200*j,655,25,p*14+j,col="#dfaa6b")
    walker(d,x,y,p,1.05)
    return im

def wheel_lane(p):
    im=overhead(3,p)
    d=ImageDraw.Draw(im)
    # At the actual crossing the ruts are visually emphasized, but the stone remains intact.
    for x in (244,478):
        d.line((x,385,x,650),fill="#668b87",width=4)
        for y in (403,637):
            d.arc((x-22,y-9,x+22,y+9),18,159,fill="#85a39c",width=2)
    cart(d,335+380*p,p)
    return im

def payoff(p):
    im=background(4).copy()
    d=ImageDraw.Draw(im)
    for bbox,color in (((42,144,677,509),"#e7b980"),((42,537,677,904),"#75aba5")):
        d.rounded_rectangle(bbox,radius=25,fill=INK,outline=color,width=3)
    for y in (508,528):
        d.line((98,y,622,y),fill="#655c51",width=1)
    top=pedestrian(p).crop((56,349,664,692)).resize((582,322),Image.Resampling.LANCZOS)
    bottom=wheel_lane(p).crop((56,335,664,690)).resize((582,325),Image.Resampling.LANCZOS)
    im.paste(top,(69,166));im.paste(bottom,(69,558))
    d=ImageDraw.Draw(im)
    for y,c in ((481,"#e7b980"),(876,"#75aba5")):
        d.line((89,y,202,y),fill=c,width=3)
    return im

def draw_scene(index,progress):
    """Return one 720x1280 RGB frame. progress is normalized within the scene."""
    p=min(1.,max(0.,float(progress)))
    if index==0:return flooded(p)
    if index==1:
        im=overhead(1,p);d=ImageDraw.Draw(im)
        for j,x in enumerate((126,361,595)):
            q=p*5+j*1.2
            a=10+(sin(q)+1)*4
            d.arc((x-75-a,526-104-a,x+75+a,526+104+a),205,295,fill=OCHRE,width=3)
        return im
    if index==2:return pedestrian(p)
    if index==3:return wheel_lane(p)
    if index==4:return payoff(p)
    raise ValueError("Expected scene index 0–4")
