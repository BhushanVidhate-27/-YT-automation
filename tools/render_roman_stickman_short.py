import math, os, random, subprocess, wave
from pathlib import Path
from math import cos, sin, pi
from functools import lru_cache
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter

OUT=Path(os.getenv("ROMAN_OUTPUT", "roman-grove-preview"))
OUT.mkdir(exist_ok=True)
W,H,FPS=720,1280,24
INK="#192827"; GOLD="#f4d288"; PALE="#f4e1b2"; BLOOM="#af5e47"
SCENES=[
("slt","Did you bring the pig?",0),
("rms","The pig? I brought an axe.",1),
("slt","Great. Put it down.",2),
("rms","In ancient Rome, the writer Cato recorded a ritual for thinning a sacred grove.",3),
("rms","Before cutting, the person offered a pig and addressed the god or goddess the grove was dedicated to.",4),
("slt","So, a protected grove. Not every tree in Rome.",5),
("rms","Right. For this grove, the axe was the easy part.",6),
]
def run(*args):return subprocess.check_output(args,timeout=300)
def font(size):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",size)
FONT=font(52)
def mix(a,b,t):return tuple(round(x+(y-x)*t) for x,y in zip(a,b))
def lerp(a,b,t):return a+(b-a)*t
def ease(t):return (1-math.cos(math.pi*max(0,min(1,t))))/2
def ellipse(d,xy,fill,outline=None,width=1):d.ellipse(tuple(round(v) for v in xy),fill=fill,outline=outline,width=width)
def centered(d,t,y,fill,size,cx=360):
    f=font(size); l,r=d.textbbox((0,0),t,font=f)[::2]
    d.text((cx-(r-l)/2,y),t,font=f,fill=fill,stroke_width=1,stroke_fill=INK)
@lru_cache(maxsize=7)
def grove(id):
    im=Image.new("RGB",(W,H));d=ImageDraw.Draw(im)
    for y in range(H):
        t=min(1,y/1080);A=(40,68,59) if id not in (3,4) else (66,62,47)
        d.line((0,y,W,y),fill=mix(A,(13,26,27),t))
    # Backlit graphic pools; the trees are deliberately irregular and layered.
    for r in range(595,0,-20):
        a=1-r/595
        ellipse(d,(360-r,339-r*.74,360+r,339+r*.74),mix((40,68,59),(121,125,75),a*.77))
    rng=random.Random(71+id)
    for j in range(25):
        x=rng.randrange(-80,800);w=rng.randrange(13,61); lean=rng.randrange(-62,63)
        bot=rng.randrange(580,870); top=rng.randrange(-220,290)
        c=rng.choice(("#365245","#486050","#55654d","#304d43","#3b5347"))
        d.polygon([(x-w*.68,bot),(x+w*.74,bot),(x+lean+w*.38,top),(x+lean-w*.38,top)],fill=c)
        for n in range(3):
            yy=top+128+n*78
            d.line((x+lean*.75,yy,x+lean*.75+rng.randrange(-124,124),yy-88),fill=c,width=max(4,w//3))
    for n in range(185):
        x=rng.randrange(-30,W+30); y=rng.randrange(-80,507);r=rng.randrange(6,38)
        ellipse(d,(x-r,y-r*.45,x+r,y+r*.45),rng.choice(("#42624d","#58704f","#476151","#536749","#6f744d")))
    d.polygon([(0,734),(136,685),(378,666),(537,687),(720,742),(720,930),(0,930)],fill="#384d3c")
    d.polygon([(0,826),(157,764),(367,733),(544,776),(720,834),(720,989),(0,989)],fill="#38483b")
    for _ in range(57):
        x=rng.randrange(W);y=rng.randrange(700,927);s=rng.randrange(5,30)
        d.line((x,y,x+s,y-rng.randrange(0,7)),fill=rng.choice(("#596248","#667053","#263f38")),width=rng.randrange(1,5))
    for X in (0,691):
        for j in range(15):
            x=X+rng.randrange(-51,62);y=rng.randrange(648,921)
            d.arc((x-38,y-94,x+38,y+8),185,318 if X<200 else 340,fill="#526e51",width=5)
    return im

def foreground(d,p,scene):
    for n in range(21):
        x=(n*79+p*(12+scene))%742-11;y=130+(n*171)%730+sin(p*3+n)*18
        r=1+n%3
        ellipse(d,(x-r,y-r,x+r,y+r),"#c8b575" if n%3==0 else "#809372")
def tree(d,x,y,s=1):
    P=lambda u,v:(x+u*s,y+v*s)
    d.polygon([P(-85,0),P(-49,-128),P(-55,-315),P(-34,-598),P(32,-685),P(73,-542),P(58,-339),P(76,-145),P(105,-6),P(34,-31),P(5,4),P(-32,-32)],fill="#6e5541",outline=INK,width=5)
    d.polygon([P(-49,-130),P(-44,-328),P(-30,-575),P(6,-633),P(18,-369),P(-14,-189),P(-22,-49)],fill="#9f7953")
    d.line([P(30,-596),P(24,-447),P(42,-292),P(29,-167),P(54,-83)],fill="#463d30",width=max(3,round(7*s)))
    for j in range(5):
        d.line((P(-32+j*12,-505+j*13),P(-41+j*13,-340+j*18)),fill="#69503b",width=3)
    d.arc((*P(-47,-341),*P(11,-255)),15,320,fill="#b08b60",width=4)
    for k,sgn in enumerate((-1,1,-1)):
        d.line([P(0,-508+k*15),P(97*sgn,-609+k*22),P(192*sgn,-706+k*18)],fill="#725944",width=max(4,round((32-k*7)*s)))
def pig(d,x,y,s,p):
    P=lambda a,b:(x+a*s,y+b*s)
    bob=sin(p*6*pi)*4
    ellipse(d,(*P(-65,-15),*P(80,16)),"#273c34")
    ellipse(d,(*P(-58,-75+bob),*P(50,-17+bob)),"#c58171",INK,3)
    ellipse(d,(*P(12,-72+bob),*P(69,-20+bob)),"#dc9a82",INK,3)
    d.polygon([P(24,-65+bob),P(32,-93+bob),P(47,-66+bob)],fill="#bd7767",outline=INK,width=2)
    ellipse(d,(*P(52,-51+bob),*P(76,-30+bob)),"#f1b399",INK,2)
    ellipse(d,(*P(49,-57+bob),*P(55,-51+bob)),INK)
    for i,a in enumerate((-37,-11,35,51)):
        b=sin(p*8*pi+i*.9)*9
        d.line((P(a,-23+bob),P(a+b,0)),fill="#955c51",width=max(4,round(8*s)))
    d.arc((*P(-75,-61+bob),*P(-49,-35+bob)),80,336,fill="#e8a188",width=max(2,round(4*s)))
def figure(d,x,y,s,kind,p,pose,face=1,talk=True):
    guard=kind=="guard"
    linen="#fff0d0" if guard else "#f3d9b3"
    edge="#121e20"
    dark="#232b2a"
    accent="#e8ab59" if guard else "#70c2b2"
    X=lambda u,v:(x+u*s*face,y+v*s)
    def E(a,b,c,f,fill,outline=None,w=3):
        xa,ya=X(a,b); xb,yb=X(c,f)
        ellipse(d,(min(xa,xb),ya,max(xa,xb),yb),fill,outline,max(1,round(w*s)))
    def L(points,col,w):
        d.line([X(a,b) for a,b in points],fill=col,width=max(1,round(w*s)),joint="curve")
    def P(points,col,outline=None,w=3):
        d.polygon([X(a,b) for a,b in points],fill=col,outline=outline,width=max(1,round(w*s)))
    def limb(points,w=15):
        L(points,edge,w+6)
        L(points,linen,w-4)
        for u,v in points[1:-1]:
            E(u-(w-4)/2,v-(w-4)/2,u+(w-4)/2,v+(w-4)/2,linen)
    stop=ease(p*7)
    react=sin(p*4*pi)*2
    lean=(0 if guard else lerp(-12,9,stop)) + react
    bob=sin(p*2*pi)*4 + (lerp(-11,3,stop) if pose=="axe" else 0)
    E(-86,-15,90,17,"#283a2e")
    hip=(lean*.35,-132)
    foot=-55 if pose=="axe" else -41
    front=63 if guard else 71
    limb([hip,(-36,-65),(foot,-8)],15)
    limb([hip,(42,-70),(front,-9)],15)
    L([(foot-12,-7),(foot+13,-7)],edge,13)
    L([(front-10,-8),(front+18,-8)],edge,13)
    L([(foot-9,-10),(foot+8,-10)],accent,4)
    L([(front-9,-11),(front+9,-11)],accent,4)
    shoulder=(lean,-260+bob)
    limb([hip,(lean*.5,-205),shoulder],21)
    # Two visual signatures: a gold wreath/neck tie, or a teal scarf.
    L([(lean-23,-253+bob),(lean+29,-251+bob)],edge,19)
    L([(lean-22,-253+bob),(lean+27,-251+bob)],accent,12)
    P([(lean-14,-252+bob),(lean-36,-201+bob),(lean-4,-220+bob)],accent,edge,3)
    if pose=="axe":
        hand=(lerp(48,104,stop),lerp(-335,-235,stop))
        elbow=(lerp(-9,60,stop),lerp(-282,-205,stop))
        limb([shoulder,elbow,hand])
        grip=(hand[0]-29,hand[1]+35)
        limb([shoulder,(lean-43,-220),grip])
        angle=lerp(-1.08,-.64,stop)+.025*sin(p*21)
        u,v=cos(angle),sin(angle)
        a=(hand[0]-105*u,hand[1]-105*v)
        b=(hand[0]+135*u,hand[1]+135*v)
        L([a,b],edge,18);L([a,b],"#d9a579",10)
        P([b,(b[0]-41*v,b[1]+41*u),(b[0]-43*v+39*u,b[1]+43*u+39*v),(b[0]+10*v+46*u,b[1]-10*u+46*v)],"#b9d4cf",edge,4)
        E(hand[0]-11,hand[1]-11,hand[0]+11,hand[1]+11,linen,edge,3)
        E(grip[0]-10,grip[1]-10,grip[0]+10,grip[1]+10,linen,edge,3)
    else:
        q=ease(p*5)
        hand=(lerp(53,121,q),lerp(-170,(-263 if pose=="stop" else -202),q))
        if pose=="idle": hand=(58,-168)
        limb([shoulder,(53,-215+bob),hand])
        limb([shoulder,(-58,-216),(-46,-162)])
        u,v=hand
        E(u-10,v-12,u+11,v+10,linen,edge,3)
        if pose=="stop":
            for j in (-9,-3,3,9):
                L([(u+j,v),(u+j-1,v-21+abs(j)*.4)],edge,6)
                L([(u+j,v-1),(u+j-1,v-20+abs(j)*.4)],linen,3)
        elif pose=="point": L([hand,(u+29,v-8)],linen,5)
    hx=lean+2; hy=-347+bob
    E(hx-73,hy-75,hx+73,hy+75,linen,edge,7)
    if guard:
        L([(hx-58,hy-47),(hx-27,hy-61),(hx+3,hy-62),(hx+36,hy-54)],"#71784a",5)
        for j in (-51,-34,-16,2,19):
            P([(hx+j,hy-56),(hx+j+9,hy-75),(hx+j+13,hy-58)],accent,edge,2)
    else:
        L([(hx-62,hy-47),(hx-44,hy-66),(hx-22,hy-74),(hx+12,hy-69)],dark,12)
        L([(hx-31,hy-69),(hx-16,hy-84),(hx+1,hy-69)],dark,7)
    eyes=(-17,28)
    blink=((p*2.1 +(.31 if guard else .57))%1)>.95
    for j in eyes:
        ex=hx+j
        if blink: L([(ex-6,hy-7),(ex+7,hy-7)],edge,5)
        else:
            E(ex-7,hy-14,ex+7,hy+8,edge)
            E(ex+1,hy-11,ex+4,hy-7,"#fff7df")
        jump=(9 if pose=="axe" and not guard else 2) + sin(p*6)*3
        L([(ex-11,hy-24-jump),(ex+8,hy-27-(jump if j<0 else 2))],edge,5)
    if talk:
        k=8+abs(sin(p*63))*15
        E(hx-5,hy+24,hx+29,hy+24+k,edge)
        if k>14:E(hx+2,hy+26,hx+23,hy+31,linen)
    elif pose=="axe":
        E(hx+2,hy+24,hx+19,hy+40,edge)
    else:
        L([(hx+2,hy+28),(hx+18,hy+31),(hx+30,hy+24)],edge,5)

def frame(id,p,saying):
    im=grove(id).copy(); d=ImageDraw.Draw(im)
    foreground(d,p,id)
    if id==0:
        tree(d,636,852,.85)
        figure(d,203,868,.94,"wood",p,"axe",1,False)
        figure(d,475,884,.85,"guard",p,"stop",-1,saying)
        # Motion lines denote arrest, not contact.
        if p<.28:
            for j in range(5):
                a=50+j*14
                d.line((a+298,448-j*9,a+335,407-j*9),fill=GOLD,width=3)
    elif id==1:
        tree(d,665,861,.93)
        figure(d,367,963,1.38,"wood",p,"axe",1,saying)
        for j in range(3):ellipse(d,(128+j*22,390-j*24,137+j*22,399-j*24),GOLD)
    elif id==2:
        tree(d,111,852,.61)
        figure(d,444,962,1.21,"guard",p,"stop",-1,saying)
        pig(d,137+120*ease(p),884,.70,p)
    elif id==3:
        tree(d,617,853,.85)
        figure(d,142,930,1.0,"guard",p,"talk",1,saying)
        # An original tablet appears in the reading reaction shot.
        y=348+26*(1-ease(p*3))
        d.rounded_rectangle((310,y,568,y+276),radius=18,fill="#403027",outline=GOLD,width=4)
        d.rounded_rectangle((322,y+12,556,y+264),radius=12,fill="#bd926a",outline=INK,width=2)
        centered(d,"CATO",y+36,GOLD,52,440)
        centered(d,"§ 139",y+112,INK,40,440)
        for i in range(5):
            d.line((340,y+189+i*11,534-i*12,y+190+i*11),fill="#74533b",width=2)
    elif id==4:
        tree(d,610,867,.86)
        figure(d,170,917,.71,"guard",p,"point",1,saying)
        pig(d,319+165*ease(p),855,.95,p)
        for j in range(5):d.arc((310-j*13,526-j*14,594+j*13,715+j*5),205,312,fill="#d7a968",width=2)
    elif id==5:
        tree(d,604,845,.79)
        figure(d,394,975,1.22,"guard",p,"talk",-1,saying)
        # Visual contrast: the halo isolates this grove rather than every tree.
        for j in range(3):
            d.arc((463-j*12,235-j*12,713+j*10,788+j*12),170,275,fill="#d3b979",width=3)
    else:
        tree(d,530,879,.89)
        figure(d,239,896,.9,"wood",p,"idle",1,saying)
        pig(d,409+74*ease(p),905,.78,p)
        q=ease(p)
        d.line((265,896,347+q*38,835+q*44),fill="#c99161",width=10)
        d.polygon([(338+q*38,826+q*44),(372+q*38,826+q*44),(380+q*38,853+q*44),(346+q*38,850+q*44)],fill="#afc0b2",outline=INK,width=3)
    # Caption cards stay clear of platform overlays and do not hide the action.
    return im

@lru_cache(maxsize=1)
def kokoro():
    from kokoro import KPipeline
    return KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M")

def audio_for(voice, line, i):
    selected="af_heart" if voice=="slt" else "am_michael"
    chunks=[np.asarray(chunk,dtype=np.float32) for _,_,chunk in
            kokoro()(line, voice=selected, speed=.94) if chunk is not None]
    if not chunks:
        raise RuntimeError("No narration returned")
    return np.concatenate(chunks)

def cap_parts(id):
    return [
      ["DID YOU BRING","THE PIG?"],
      ["THE PIG?","I BROUGHT AN AXE."],
      ["GREAT.","PUT IT DOWN."],
      ["IN ANCIENT ROME,","THE WRITER CATO","RECORDED A RITUAL","FOR THINNING","A SACRED GROVE."],
      ["BEFORE CUTTING,","THE PERSON OFFERED A PIG","AND ADDRESSED THE GOD","OR GODDESS THE GROVE","WAS DEDICATED TO."],
      ["SO, A PROTECTED GROVE.","NOT EVERY TREE IN ROME."],
      ["RIGHT. FOR THIS GROVE,","THE AXE WAS THE EASY PART."],
    ][id]
def caption(d, line):
    f=font(34 if len(line)>23 else 43)
    b=d.textbbox((0,0),line,font=f)
    width=b[2]-b[0]
    d.rounded_rectangle((max(24,(W-width)/2-18),977,min(W-24,(W+width)/2+18),1059),
        radius=21,fill="#142625",outline="#4f6250",width=2)
    d.text(((W-width)/2,994),line,font=f,fill="#f6dc96" if "PIG" in line or "AXE" in line else PALE)
def ts(t):
    m=round(t*1000); h,m=divmod(m,3600000); minute,m=divmod(m,60000);s,ms=divmod(m,1000)
    return f"{h:02}:{minute:02}:{s:02},{ms:03}"
def main():
    tracks=[]; beats=[]; cards=[]; off=0; captions=[]
    for i,(voice,line,scene) in enumerate(SCENES):
        data=audio_for(voice,line,i)
        frames=math.ceil((len(data)/24000 + (.48 if i<3 else .65))*FPS)
        full=np.pad(data,(0,frames*1000-len(data)))
        cuts=cap_parts(i); lengths=[max(1,len(l)) for l in cuts]
        bounds=[0]
        for j in range(len(cuts)):
            bounds.append(round((len(data)/1000)*sum(lengths[:j+1])/sum(lengths)))
        bounds[-1]=frames
        for j,line in enumerate(cuts):
            captions.extend([str(len(captions)//4+1),f"{ts((off+bounds[j])/FPS)} --> {ts((off+bounds[j+1])/FPS)}",line,""])
        beats.append((scene,frames,full,bounds,cuts))
        tracks.append(full)
        off+=frames
    y=np.concatenate(tracks)
    t=np.arange(len(y))/24000
    # Quiet synthesized forest air, warm underscore and beat-aligned hand foley.
    rng=np.random.default_rng(1002)
    wind=np.convolve(rng.normal(0,1,len(y)),np.ones(100)/100,'same')
    bed=(.009*np.sin(2*np.pi*73.42*t)+.006*np.sin(2*np.pi*110*t))*(.5+.5*np.sin(t*.44)**2)+.028*wind
    y=np.clip(y*.93+bed,-.98,.98)
    audio=OUT/"final_audio.wav"
    with wave.open(str(audio),"wb") as f:
        f.setparams((1,2,24000,0,"NONE","not compressed"))
        f.writeframes((y*32767).astype("<i2").tobytes())
    final=OUT/"Roman_Stickman_Short.mp4"
    cmd=["ffmpeg","-hide_banner","-loglevel","error","-y","-f","rawvideo","-pix_fmt","rgb24",
        "-s",f"{W}x{H}","-r",str(FPS),"-i","pipe:0","-i",str(audio),"-vf","format=yuv420p,setsar=1",
        "-c:v","libx264","-threads","4","-preset","veryfast","-crf","20","-color_range","tv",
        "-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709",
        "-af","loudnorm=I=-16:TP=-1.5:LRA=9","-c:a","aac","-b:a","128k","-ar","48000","-movflags","+faststart",
        "-shortest",str(final)]
    pp=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
      for id,n,data,bounds,cues in beats:
        for f in range(n):
          progress=f/max(1,n-1)
          speaking=float(np.mean(np.abs(data[f*1000:(f+1)*1000])))>.012
          im=frame(id,progress,speaking)
          d=ImageDraw.Draw(im)
          j=min(len(cues)-1,next((j for j in range(len(cues)) if bounds[j]<=f<bounds[j+1]),len(cues)-1))
          caption(d,cues[j])
          if f==n//3 or (id==0 and f==0):cards.append(im.resize((180,320)))
          pp.stdin.write(im.tobytes())
        print("rendered shot",id,n,flush=True)
    finally:
      pp.stdin.close()
    if pp.wait():raise RuntimeError("FFmpeg render failed")
    sheet=Image.new("RGB",(720,640),INK)
    for i,card in enumerate(cards):sheet.paste(card,((i%4)*180,(i//4)*320))
    sheet.save(OUT/"Roman_Stickman_Contact_Sheet.jpg",quality=93)
    (OUT/"Roman_Stickman_Captions.srt").write_text("\n".join(captions),encoding="utf-8")
    print(final,off/FPS,flush=True)
if __name__=="__main__":main()

