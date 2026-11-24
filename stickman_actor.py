"""Original reusable animated stickman, composited over each rendered scene.

Procedural 2D rig: eyes blink, mouth opens/closes, arms gesture, legs move.
This is actual changing character artwork, not a Ken Burns still-image effect.
Mouth animation is rhythmic, not phoneme-accurate lip synchronization.
"""
import math
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw

RIG_FPS = 12
RIG_FRAMES = 24


def draw_character(phase, size=(360, 540)):
    """Draw an original stickman on transparent RGBA, one animation frame."""
    w,h=size
    im=Image.new("RGBA",size,(0,0,0,0))
    d=ImageDraw.Draw(im)
    p=phase % RIG_FRAMES
    t=2*math.pi*p/RIG_FRAMES
    bob=int(5*math.sin(t))
    blink=p in (0,1,15)
    mouth_open=p%7 in (2,3,4)
    gesture=math.sin(t)
    ink=(16,18,23,255)
    # Subtle light rim for readability on historical illustrations.
    d.ellipse((91,35+bob,267,211+bob),fill=(252,250,241,245),outline=ink,width=9)
    # Eyebrows and blinking eyelids.
    d.line((126,97+bob,160,91+bob),fill=ink,width=5)
    d.line((201,91+bob,235,97+bob),fill=ink,width=5)
    for x in (145,216):
        if blink:
            d.line((x-12,124+bob,x+12,124+bob),fill=ink,width=5)
        else:
            d.ellipse((x-7,109+bob,x+7,134+bob),fill=ink)
    if mouth_open:
        d.ellipse((169,150+bob,195,178+bob),fill=(35,35,40,255))
    else:
        d.arc((161,144+bob,201,174+bob),5,165,fill=ink,width=5)
    # Torso, arms, legs are independently positioned by the animation phase.
    neck=(180,209+bob)
    hip=(180,374+bob)
    d.line((neck[0],neck[1],hip[0],hip[1]),fill=ink,width=13)
    left_hand=(91+int(18*gesture),300+int(13*gesture)+bob)
    right_hand=(276-int(23*gesture),246-int(35*gesture)+bob)
    d.line((179,247+bob,left_hand[0],left_hand[1]),fill=ink,width=12)
    d.line((182,247+bob,right_hand[0],right_hand[1]),fill=ink,width=12)
    d.ellipse((left_hand[0]-8,left_hand[1]-8,left_hand[0]+8,left_hand[1]+8),fill=ink)
    d.ellipse((right_hand[0]-8,right_hand[1]-8,right_hand[0]+8,right_hand[1]+8),fill=ink)
    stride=int(14*math.sin(t))
    d.line((hip[0],hip[1],124+stride,486+bob),fill=ink,width=13)
    d.line((hip[0],hip[1],232-stride,486+bob),fill=ink,width=13)
    d.line((109+stride,487+bob,147+stride,487+bob),fill=ink,width=11)
    d.line((215-stride,487+bob,252-stride,487+bob),fill=ink,width=11)
    return im


def generate_frames(directory, size=(360,540)):
    folder=Path(directory)
    folder.mkdir(parents=True,exist_ok=True)
    for i in range(RIG_FRAMES):
        draw_character(i,size).save(folder/f"stick_{i:03d}.png")
    return folder


def composite(input_video, output_video, seconds, workdir, side="left"):
    """Loop actual 2D character frames over a full scene; retain source audio."""
    source=Path(input_video)
    dest=Path(output_video)
    folder=generate_frames(Path(workdir)/"stickman_frames")
    x="W-w-28" if side=="right" else "28"
    # 24 transparent images @12 fps repeat continuously; source clips remain 24 fps.
    filter_graph=(
        "[1:v]format=rgba,scale=iw*0.40:ih*0.40[actor];"
        f"[0:v][actor]overlay=x={x}:y=H-h-10:shortest=1:"
        "format=auto,format=yuv420p[out]"
    )
    cmd=["ffmpeg","-hide_banner","-loglevel","error","-y",
         "-i",str(source),"-stream_loop","-1","-framerate",str(RIG_FPS),
         "-i",str(folder/"stick_%03d.png"),"-filter_complex",filter_graph,
         "-map","[out]","-map","0:a?","-t",str(seconds),
         "-c:v","libx264","-preset","veryfast","-crf","21",
         "-pix_fmt","yuv420p","-c:a","copy","-movflags","+faststart",str(dest)]
    subprocess.run(cmd,check=True)
    if not dest.exists() or dest.stat().st_size<1000:
        raise RuntimeError("Animated stickman composite missing or empty")
    return dest
