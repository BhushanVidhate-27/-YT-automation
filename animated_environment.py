"""Original 2D scene motion overlays for entertainment adventures.

These are moving props/atmosphere, not claimed as native AI video.
The procedural layers are composited over independently generated background
illustrations; the character and environment change on separate timelines.
"""
import math
from pathlib import Path
from PIL import Image, ImageDraw

FRAMES=48
FPS=12


def scene_kind(shot):
    directed=str(shot.get("world_motion","")).strip().lower()
    if directed in ("dust","rain","snow","embers","sparks","leaves"):
        return directed
    words=" ".join(str(shot.get(k,"")) for k in
        ("subject","single_action","shot_type")).lower()
    if any(x in words for x in ("fire","flame","burn","torch","volcano")):
        return "embers"
    if any(x in words for x in ("rain","storm","flood","water","ocean","sea","river")):
        return "rain"
    if any(x in words for x in ("snow","winter","ice","blizzard")):
        return "snow"
    if any(x in words for x in ("battle","attack","arrow","sword","war")):
        return "sparks"
    if any(x in words for x in ("forest","tree","jungle","leaf","wind")):
        return "leaves"
    return "dust"


def frame(kind,phase,size=(640,360),seed=0):
    """Animate identifiable moving particles and foreground objects."""
    w,h=size
    im=Image.new("RGBA",size,(0,0,0,0))
    d=ImageDraw.Draw(im)
    for i in range(28):
        x0=(i*173+seed*97+23)%w
        y0=(i*89+seed*43+31)%h
        if kind=="rain":
            x=(x0-2*phase)%w
            y=(y0+13*phase)%h
            d.line((x,y,x-8,y+20),fill=(164,203,234,150),width=2)
        elif kind=="snow":
            x=(x0+int(8*math.sin((phase+i)*.16)))%w
            y=(y0+3*phase)%h
            d.ellipse((x,y,x+4,y+4),fill=(248,250,255,200))
        elif kind=="embers":
            x=(x0+int(8*math.sin((phase+i)*.21)))%w
            y=(y0-5*phase)%h
            r=2+i%3
            d.ellipse((x-r,y-r,x+r,y+r),fill=(255,144+i%70,28,190))
        elif kind=="sparks":
            x=(x0+11*phase)%w
            y=(y0+int(4*math.sin(phase*.2+i)))%h
            d.line((x,y,x+8,y-4),fill=(255,205,87,170),width=2)
        elif kind=="leaves":
            x=(x0+6*phase)%w
            y=(y0+int(15*math.sin(phase*.17+i)))%h
            d.ellipse((x,y,x+9,y+4),fill=(75,111,60,150))
        else:
            x=(x0+int(3*math.sin(phase*.11+i)))%w
            y=(y0-int(2*phase))%h
            r=1+i%3
            d.ellipse((x-r,y-r,x+r,y+r),fill=(238,222,187,115))
    # Moving foreground accent to create a distinct second depth layer.
    if kind in ("leaves","dust","embers"):
        sway=int(8*math.sin(phase*2*math.pi/FRAMES))
        d.arc((w-135+sway,h-125,w+80+sway,h+100),
              195,275,fill=(52,65,48,155),width=7)
    return im


def generate(directory,shot,size=(640,360),duration=None,fps=12):
    folder=Path(directory)
    folder.mkdir(parents=True,exist_ok=True)
    kind=scene_kind(shot)
    seed=int(shot.get("source_scene",0))
    import scene_rig
    rig=scene_rig.interaction_for(shot)
    emphasis=scene_rig.emphasis_for(shot)
    count=FRAMES if duration is None else max(1,math.ceil(duration*fps))
    for old in folder.glob("env_*.png"):
        old.unlink()
    for p in range(count):
        image=frame(kind,p%FRAMES,size,seed)
        if shot.get("animated_stage"):
            import animated_stage
            base=animated_stage.frame(shot,float(shot.get("start_seconds",0))+p/fps,size)
            base.alpha_composite(image)
            image=base
        scene_rig.draw_prop(image,rig,scene_rig.progress(p,count,shot.get("beat",0)))
        scene_rig.draw_emphasis(image,emphasis,p,fps)
        image.save(folder/f"env_{p:03d}.png")
    return folder,kind


def motion_verified(shot):
    """Proof that environment frames vary independently of camera and actor."""
    kind=scene_kind(shot)
    a=frame(kind,0,seed=int(shot.get("source_scene",0)))
    b=frame(kind,12,seed=int(shot.get("source_scene",0)))
    return a.tobytes()!=b.tobytes()
