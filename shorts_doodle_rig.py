"""Deterministic articulated 2D presenter. No model-generated executable code."""
import math
POSES={
 "explain":(0,-.8,.2,.4,0), "point_left":(-1.15,-.45,.15,.2,0),
 "point_right":(-.15,-.2,1.15,.45,0), "think":(-.25,-.3,.8,-1.6,.12),
 "surprise":(-1.1,-.7,1.1,.7,-.08), "walk":(-.35,.25,.35,-.25,0),
 "celebrate":(-1.4,-.6,1.4,.6,0), "idle":(-.15,.1,.15,-.1,0)}
def validate(c):
    if not isinstance(c,dict) or c.get("pose") not in POSES: raise ValueError("rig pose")
    if c.get("side") not in ("left","right","center"): raise ValueError("rig side")
    if c.get("expression") not in ("neutral","happy","curious","surprised"): raise ValueError("expression")
    if c.get("end_pose",c["pose"]) not in POSES: raise ValueError("end pose")
def draw(d,c,t,duration):
    validate(c)
    u=min(1,max(0,(t-.15)/max(.3,duration*.35))); u=u*u*(3-2*u)
    p=POSES[c["pose"]];q=POSES[c.get("end_pose",c["pose"])]
    a=[x+(y-x)*u for x,y in zip(p,q)]
    cx={"left":175,"center":360,"right":545}[c["side"]];cy=755
    bob=3*math.sin(t*5); cy+=bob
    color="#20303a";accent="#da582e";skin="#faf5e8"
    def line(points,fill=color,width=8): d.line(points,fill=fill,width=width,joint="curve")
    def end(pt,angle,length): return (pt[0]+math.sin(angle)*length,pt[1]+math.cos(angle)*length)
    # Layered hierarchy: hips -> torso -> shoulders -> elbows -> wrists.
    hip=(cx,cy+68); neck=(cx+a[4]*35,cy-30)
    walking=c["pose"]=="walk" or c.get("end_pose")=="walk"
    for sign in (-1,1):
        angle=sign*(.25+(.45*math.sin(t*7) if walking else 0))
        knee=end((hip[0]+sign*14,hip[1]),angle,48)
        ankle=end(knee,-angle*.7,42)
        line([(hip[0]+sign*14,hip[1]),knee,ankle]);line([ankle,(ankle[0]+sign*16,ankle[1])])
    d.rounded_rectangle((cx-32,cy-32,cx+32,cy+75),radius=23,fill="#f5c3a9",outline=color,width=7)
    for sign,angle,bend in ((-1,a[0],a[1]),(1,a[2],a[3])):
        shoulder=(neck[0]+sign*29,neck[1]+14)
        elbow=end(shoulder,angle,47);wrist=end(elbow,angle+bend,43)
        line([shoulder,elbow,wrist]);d.ellipse((wrist[0]-7,wrist[1]-7,wrist[0]+7,wrist[1]+7),fill=skin,outline=color,width=4)
    hx,hy=neck[0],neck[1]-43
    d.ellipse((hx-39,hy-39,hx+39,hy+39),fill=skin,outline=color,width=7)
    blink=t%3.4>3.25
    for sign in (-1,1):
        ex=hx+sign*13
        if blink: line([(ex-4,hy-5),(ex+4,hy-5)],width=3)
        else: d.ellipse((ex-3,hy-8,ex+3,hy-1),fill=color)
    expression=c["expression"]
    if expression=="surprised": d.ellipse((hx-5,hy+9,hx+5,hy+20),outline=color,width=3)
    elif expression=="happy": d.arc((hx-12,hy+1,hx+12,hy+20),0,180,fill=color,width=3)
    else: line([(hx-7,hy+13),(hx+7,hy+13)],width=3)
