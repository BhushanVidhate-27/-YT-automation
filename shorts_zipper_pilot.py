"""Original fictional Hindi visual Short. Produces a local preview, not an upload."""
import argparse
import math
from pathlib import Path
import random
import subprocess
import wave
from PIL import Image, ImageDraw, ImageFont

W,H,FPS = 720,1280,24
LENGTH = 19
PAPER, INK, RED, AQUA, GOLD = "#f7eed8","#202438","#e54e40","#147d85","#ffc857"
FONT_PATH = "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf"

def font(n):
    return ImageFont.truetype(FONT_PATH,n)

def ramp(t,a,b):
    u = min(1,max(0,(t-a)/(b-a)))
    return u*u*(3-2*u)

def stick(d,x,y,t,grab=None,panic=False):
    arm=math.sin(t*11)*17
    ball=(x,y-190)
    d.ellipse((x-39,y-229,x+39,y-151),fill=PAPER,outline=INK,width=9)
    for o in (-11,11):
        d.ellipse((x+o-4,y-198,x+o+4,y-188),fill=INK)
    if panic: d.ellipse((x-8,y-180,x+8,y-161),outline=INK,width=4)
    else: d.arc((x-10,y-186,x+12,y-171),0,160,fill=INK,width=4)
    p=(x,y-148); hip=(x+int(arm*.2),y-72)
    d.line((p,hip),fill=INK,width=11)
    d.line((hip,(x-25+arm,y-30),(x-34+arm,y)),fill=INK,width=10,joint="curve")
    d.line((hip,(x+22-arm,y-26),(x+35-arm,y)),fill=INK,width=10,joint="curve")
    d.line((p,(x-31,y-120),(x-55+arm,y-93)),fill=INK,width=9,joint="curve")
    d.line((p,(x+42,y-126),grab or (x+58-arm,y-96)),fill=INK,width=9,joint="curve")

def apple(d,x,y,sz=12):
    d.ellipse((x-sz,y-sz,x+sz,y+sz),fill=RED,outline=INK,width=3)
    d.line((x,y-sz,x+4,y-sz-6),fill=INK,width=3)

def make_frame(t):
    im=Image.new("RGB",(W,H),PAPER); d=ImageDraw.Draw(im)
    d.rounded_rectangle((31,38,689,1229),37,outline="#e6d6b1",width=3)
    d.text((65,69),"काल्पनिक कहानी",fill=INK,font=font(26))
    d.text((65,107),"सड़क की ज़िप",fill=INK,font=font(54))
    # Pale city silhouettes; motion and contrast stay in the road and the characters.
    for i in range(7):
        x=61+i*85; top=450-(i*29%89); ht=527-(i*13%38)
        d.rectangle((x,top,x+60,ht),fill="#e8dbc1")
        d.polygon(((x-8,top),(x+31,top-23),(x+68,top)),fill="#e8dbc1")
        d.rounded_rectangle((x+22,top+17,x+38,ht),9,fill=PAPER)
    d.ellipse((520,265,604,349),fill="#f2d294")
    d.polygon(((59,570),(661,570),(682,936),(38,936)),fill="#d7bd94")
    d.line((56,577,661,577),fill=INK,width=5)
    z=513-232*ramp(t,.3,4.8)+280*ramp(t,11,15)
    y=787
    d.polygon(((53,764),(z,752),(602,621),(657,626),(z,817),(47,818)),fill=INK)
    for i in range(12):
        xx=58+i*49
        xx0=min(xx,z)
        if xx > z:
            delta=(xx-z)*.22
            for sign in [-1,1]:
                yy=y+sign*(15+delta)
                d.rounded_rectangle((xx-12,yy-7,xx+13,yy+7),4,fill=GOLD)
        elif i%2==0:
            d.rounded_rectangle((xx0-11,y-13,xx0+11,y+13),4,fill=GOLD)
    sx=365-175*ramp(t,.35,4.8)+45*ramp(t,14.8,17.2)
    stick(d,sx,732,t if t<5 else .12,(z-11,y-18) if t<5.4 else None,panic=5<t<10)
    d.rounded_rectangle((z-28,y-26,z+33,y+23),12,fill=RED,outline=INK,width=5)
    d.rounded_rectangle((z-11,y-14,z+14,y+10),6,outline=PAPER,width=4)
    cx=625-200*ramp(t,2.6,6.5)+130*ramp(t,13.3,16)
    cy=705+55*ramp(t,5.6,7.5)-55*ramp(t,12.8,15.6)-52*ramp(t,15.3,17.7)
    cx+=255*ramp(t,15.3,18)
    if t<18.2:
        d.rounded_rectangle((cx-62,cy-41,cx+56,cy+7),12,fill=AQUA,outline=INK,width=6)
        d.line((cx-49,cy-42,cx-11,cy-74,cx+31,cy-74,cx+48,cy-40),fill=INK,width=5,joint="curve")
        for dx in (-39,37):
            wy=cy+10+(10 if dx==37 else -4)*ramp(t,5,7)
            d.ellipse((cx+dx-17,wy-17,cx+dx+17,wy+17),fill=INK)
            d.ellipse((cx+dx-7,wy-7,cx+dx+7,wy+7),fill=PAPER)
        for j in range(3):
            if t<7.7: apple(d,cx-32+j*27,cy-48,12)
            elif t<14:
                dt=t-7.7
                apple(d,cx-27+j*27+(j-1)*34*min(dt,2),min(802,cy-44-76*math.sin(min(dt,1.30)*2.4)+42*dt),12)
    if t>14:
        dx=405+57*ramp(t,14,19)
        d.rounded_rectangle((dx-68,842,dx+76,917),16,fill=AQUA,outline=INK,width=5)
        d.arc((dx-30,813,dx+38,873),180,360,fill=INK,width=5)
        fall=ramp(t,14.4,16.1)
        apple(d,dx+8,676+160*fall,16)
    text=("उसने सड़क की ज़िप खींची।" if t<3.8 else "गाड़ी बीच में अटक गई।" if t<8.4
          else "सारे सेब सड़क में गिर गए।" if t<13.2 else "सेब मिल गए। गाड़ी गई।")
    d.rounded_rectangle((59,999,661,1105),24,fill=INK)
    d.text((W//2,1054),text,anchor="mm",fill=PAPER,font=font(41))
    return im

def sfx(path):
    sr=24_000
    events=[(.30,.65,420,155,.22),(3.9,.18,147,88,.35),(5.9,.32,100,55,.43),
            (7.65,.19,560,300,.21),(8.0,.17,500,275,.20),(8.27,.17,610,319,.21),
            (12.95,.75,220,800,.26),(15.8,.50,523,784,.19)]
    random.seed(402)
    import array
    buf=array.array("h")
    for i in range(sr*LENGTH):
        t=i/sr; s=0.
        for start,n,f0,f1,g in events:
            k=t-start
            if 0<=k<n:
                env=min(k/.025,1.)*((1-k/n)**1.5)
                ph=2*math.pi*(f0*k+(f1-f0)*k*k/(2*n))
                s+=g*env*(math.sin(ph)+.18*random.uniform(-1,1))
        buf.append(int(30000*max(-1,min(s,1))))
    with wave.open(str(path),"wb") as f:
        f.setparams((1,2,sr,0,"NONE","not compressed"));f.writeframes(buf.tobytes())

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    a.output.parent.mkdir(parents=True,exist_ok=True)
    wav=a.output.with_suffix(".wav"); sfx(wav)
    cmd=["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pixel_format","rgb24",
         "-video_size",f"{W}x{H}","-framerate",str(FPS),"-i","-","-i",str(wav),
         "-c:v","libx264","-preset","fast","-crf","20","-pix_fmt","yuv420p","-c:a","aac","-b:a","96k",
         "-shortest","-movflags","+faststart",str(a.output)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as p:
        for i in range(FPS*LENGTH):
            p.stdin.write(make_frame(i/FPS).tobytes())
        p.stdin.close()
        if p.wait(): raise SystemExit("render failed")

if __name__=="__main__":
    main()
