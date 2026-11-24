"""Speech-reactive 2D character performance for original stickman episodes.

The mouth is driven by measured short-time speech energy, not a free-running
loop. This is amplitude synchronization, NOT phoneme-accurate lip sync.
"""
import math
import subprocess
import wave
from pathlib import Path

from PIL import Image, ImageDraw


def voice_activity(path, *, sample_hz=12):
    """Decode WAV or MP3 with ffmpeg and calculate deterministic 12Hz RMS."""
    result=subprocess.run(
        ["ffmpeg","-hide_banner","-loglevel","error","-i",str(path),
         "-ac","1","-ar","12000","-f","s16le","-"],
        capture_output=True,check=True)
    import array
    pcm=array.array("h")
    pcm.frombytes(result.stdout)
    step=12000//sample_hz
    activity=[]
    for i in range(0,len(pcm),step):
        window=pcm[i:i+step]
        if not window:
            break
        rms=math.sqrt(sum(int(s)*int(s) for s in window)/len(window))
        activity.append(rms)
    # Dynamic threshold prevents a quiet voice from always appearing silent.
    ordered=sorted(activity)
    typical=ordered[int(len(ordered)*0.65)] if ordered else 0
    floor=max(130,typical*0.32)
    ceiling=max(floor*2.0,typical*1.8)
    return [max(0.0,min(1.0,(v-floor)/(ceiling-floor))) for v in activity]


def draw_actor(frame, *, energy=0.0, action="talk", size=(360,540), prop=None, mouth_shape=None, contact_hand=None):
    """Distinct gestures, expressive eyes and speech-energy-driven mouth."""
    w,h=size
    image=Image.new("RGBA",size,(0,0,0,0))
    d=ImageDraw.Draw(image)
    phase=frame%48
    t=2*math.pi*phase/48
    walking=action in ("walk","run","escape")
    running=action in ("run","escape")
    stride=math.sin(t*(3 if running else 2))
    bob=int((7 if walking else 3)*abs(stride))
    blink=phase in (0,1,23)
    ink=(20,21,26,255)
    # One unique design with a warm face, rather than a copied mascot.
    d.ellipse((91,35+bob,267,211+bob),fill=(253,249,238,255),outline=ink,width=9)
    for x in (144,214):
        if blink:
            d.line((x-12,123+bob,x+12,123+bob),fill=ink,width=5)
        else:
            d.ellipse((x-7,108+bob,x+7,135+bob),fill=ink)
    d.line((122,93+bob,159,89+bob),fill=ink,width=5)
    d.line((199,89+bob,237,93+bob),fill=ink,width=5)
    # Measured amplitude produces a closed/resting mouth in silent passages.
    if energy<0.05 or mouth_shape in ("closed","rest"):
        d.arc((159,147+bob,200,177+bob),8,171,fill=ink,width=5)
    elif mouth_shape=="wide":
        d.ellipse((155,156+bob,207,176+bob),fill=ink)
    elif mouth_shape=="round":
        d.ellipse((170,148+bob,194,179+bob),fill=ink)
    elif mouth_shape=="teeth":
        d.rounded_rectangle((161,154+bob,201,170+bob),radius=4,fill=ink)
        d.line((165,158+bob,197,158+bob),fill=(255,250,238,255),width=3)
    else:
        open_height=int(5+25*energy)
        d.ellipse((170,160-open_height//3+bob,193,160+open_height+bob),
                  fill=(35,30,35,255))
    d.line((180,210+bob,180,375+bob),fill=ink,width=13)
    if action=="point":
        hands=((86,295+bob),(286,167+bob))
    elif action=="surprised":
        hands=((102,142+bob),(259,142+bob))
    elif walking:
        hands=((103+int(20*stride),295+bob),
               (254-int(20*stride),286+bob))
    else:
        hands=((94+int(15*math.sin(t)),292+bob),
               (266-int(25*math.sin(t)),245-int(25*math.sin(t))+bob))
    if contact_hand is not None:
        hands=(hands[0],contact_hand)
    for x,y in hands:
        d.line((180,248+bob,x,y),fill=ink,width=12)
        d.ellipse((x-7,y-7,x+7,y+7),fill=ink)
    # A small original rigged object follows the actor's hand exactly.
    # Only supported tangible props are drawn; no arbitrary text from the model.
    if prop:
        x,y=hands[1]
        if prop=="torch":
            d.line((x,y+28,x,y-38),fill=(115,78,42,255),width=10)
            sway=int(7*math.sin(t*3))
            d.polygon([(x-13,y-39),(x+sway,y-76),(x+13,y-39)],fill=(251,150,45,255))
        elif prop=="book":
            d.rounded_rectangle((x-20,y-25,x+18,y+13),radius=3,
                                fill=(190,136,77,255),outline=ink,width=3)
            d.line((x-12,y-20,x-12,y+8),fill=ink,width=2)
        elif prop=="rope":
            d.arc((x-12,y-4,x+38,y+64),10,335,fill=(155,114,65,255),width=7)
        elif prop=="key":
            d.ellipse((x-14,y-20,x+4,y-2),outline=(214,168,67,255),width=5)
            d.line((x-4,y-2,x+20,y+22,x+26,y+16),fill=(214,168,67,255),width=5)
    offset=int((26 if running else 13)*stride) if walking else int(4*math.sin(t))
    d.line((180,374+bob,125+offset,487+bob),fill=ink,width=13)
    d.line((180,374+bob,231-offset,487+bob),fill=ink,width=13)
    d.line((109+offset,487+bob,147+offset,487+bob),fill=ink,width=11)
    d.line((215-offset,487+bob,252-offset,487+bob),fill=ink,width=11)
    return image


def action_for_shot(shot):
    """Prefer director-approved action enum; fall back to narration heuristics."""
    requested=str(shot.get("character_action","")).strip().lower()
    if requested in ("talk","walk","run","point","surprised"):
        return requested
    text=" ".join(str(shot.get(k,"")) for k in
                  ("single_action","subject","shot_type")).lower()
    if any(w in text for w in ("escape","flee","sprint","chase","run ")):
        return "run"
    if any(w in text for w in ("walk","travel","enter","approach","explore")):
        return "walk"
    if any(w in text for w in ("point","show","indicate","explain")):
        return "point"
    if any(w in text for w in ("shock","surprise","fear","panic","scream")):
        return "surprised"
    return "talk"


def prop_for_shot(shot):
    text=str(shot.get("prop","")).lower()
    for name,keywords in (("torch",("torch","lantern")),("book",("book","journal","notebook")),
                          ("rope",("rope","cord")),("key",("key",))):
        if any(word in text.split() for word in keywords):
            return name
    return None


def generate_performance(directory, energies, *, start_seconds, duration_seconds,
                         action="talk", fps=12, prop=None, mouth_shapes=None, interaction="none", beat=0):
    """Render actual transparent PNG performance with audio-derived visemes."""
    folder=Path(directory)
    folder.mkdir(parents=True,exist_ok=True)
    count=max(1,math.ceil(duration_seconds*fps))
    import scene_rig
    for old in folder.glob("actor_*.png"):
        old.unlink()
    for i in range(count):
        absolute_index=int((start_seconds+i/fps)*fps)
        energy=energies[min(absolute_index,len(energies)-1)] if energies else 0
        shape=mouth_shapes[absolute_index] if mouth_shapes and absolute_index<len(mouth_shapes) else None
        contact=scene_rig.contact(interaction,scene_rig.progress(i,count,beat))
        draw_actor(i,energy=energy,action=action,prop=prop,mouth_shape=shape,contact_hand=contact).save(folder/f"actor_{i:05d}.png")
    return folder,count


def composite(input_video,output_video,seconds,workdir,*,energies,
              start_seconds=0.0,side="left",action="talk",fps=12,shot=None,mouth_shapes=None):
    """Overlay scene-timed speaking and gesturing character over the clip."""
    source=Path(input_video)
    dest=Path(output_video)
    import scene_rig
    shot=shot or {}
    interaction=scene_rig.interaction_for(shot)
    if interaction!="none":
        side="left"
        action="point"
    folder,count=generate_performance(
        workdir,energies,start_seconds=start_seconds,
        duration_seconds=seconds,action=action,fps=fps,
        prop=prop_for_shot(shot) if interaction=="none" else None,
        mouth_shapes=mouth_shapes,interaction=interaction,beat=shot.get("beat",0))
    import animated_environment
    env_folder,kind=animated_environment.generate(Path(workdir)/"environment",shot,duration=seconds,fps=fps)
    info=subprocess.run([
        "ffprobe","-v","error","-select_streams","v:0",
        "-show_entries","stream=width,height","-of","json",str(source)
    ],capture_output=True,text=True,check=True)
    import json
    video_info=json.loads(info.stdout)["streams"][0]
    width,height=int(video_info["width"]),int(video_info["height"])
    if interaction!="none" and (width,height)!=(1280,720):
        raise ValueError("Physical scene rigs currently require the 720p pilot stage")
    x="W-w-28" if side=="right" else "28"
    if action in ("walk","run","escape"):
        # Translate the actual rig through the frame instead of walking in place.
        distance="(W-w-56)"
        progress=f"min(1,t/{max(.1,float(seconds)):.5f})"
        x=f"W-w-28-{distance}*{progress}" if side=="right" else f"28+{distance}*{progress}"
    filters=(
        "[1:v]format=rgba,scale=iw*0.40:ih*0.40[actor];"
        f"[2:v]format=rgba,scale={width}:{height}[environment];"
        "[0:v][environment]overlay=0:0:shortest=1[world];"
        f"[world][actor]overlay=x='{x}':y=H-h-10:shortest=1:"
        "format=auto,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
        "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709[out]"
    )
    cmd=["ffmpeg","-hide_banner","-loglevel","error","-y",
         "-i",str(source),"-framerate",str(fps),"-i",str(folder/"actor_%05d.png"),
         "-stream_loop","-1","-framerate",str(fps),
         "-i",str(env_folder/"env_%03d.png"),
         "-filter_complex",filters,"-map","[out]","-map","0:a?",
         "-t",str(seconds),"-r","24","-c:v","libx264","-profile:v","high","-preset","veryfast",
         "-crf","21","-pix_fmt","yuv420p","-color_range","tv",
         "-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709",
         # Write explicit H.264 VUI as well as container metadata so stream-copy
         # concatenation and subsequent audio remuxes retain the SDR contract.
         "-bsf:v","h264_metadata=video_full_range_flag=0:colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1",
         "-c:a","copy","-movflags","+faststart+write_colr",str(dest)]
    subprocess.run(cmd,check=True)
    if not dest.exists() or dest.stat().st_size<1000:
        raise RuntimeError("Missing animated character scene")
    return dest
