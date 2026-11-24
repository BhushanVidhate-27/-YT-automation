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


def draw_actor(frame, *, energy=0.0, action="talk", size=(360,540)):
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
    if energy<0.08:
        d.arc((159,147+bob,200,177+bob),8,171,fill=ink,width=5)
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
    for x,y in hands:
        d.line((180,248+bob,x,y),fill=ink,width=12)
        d.ellipse((x-7,y-7,x+7,y+7),fill=ink)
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


def generate_performance(directory, energies, *, start_seconds, duration_seconds,
                         action="talk", fps=12):
    """Render actual transparent PNG performance with audio-derived visemes."""
    folder=Path(directory)
    folder.mkdir(parents=True,exist_ok=True)
    count=max(1,math.ceil(duration_seconds*fps))
    for i in range(count):
        absolute_index=int((start_seconds+i/fps)*fps)
        energy=energies[min(absolute_index,len(energies)-1)] if energies else 0
        draw_actor(i,energy=energy,action=action).save(folder/f"actor_{i:05d}.png")
    return folder,count


def composite(input_video,output_video,seconds,workdir,*,energies,
              start_seconds=0.0,side="left",action="talk",fps=12,shot=None):
    """Overlay scene-timed speaking and gesturing character over the clip."""
    source=Path(input_video)
    dest=Path(output_video)
    folder,count=generate_performance(
        workdir,energies,start_seconds=start_seconds,
        duration_seconds=seconds,action=action,fps=fps)
    import animated_environment
    env_folder,kind=animated_environment.generate(Path(workdir)/"environment",shot or {})
    info=subprocess.run([
        "ffprobe","-v","error","-select_streams","v:0",
        "-show_entries","stream=width,height","-of","json",str(source)
    ],capture_output=True,text=True,check=True)
    import json
    video_info=json.loads(info.stdout)["streams"][0]
    width,height=int(video_info["width"]),int(video_info["height"])
    x="W-w-28" if side=="right" else "28"
    filters=(
        "[1:v]format=rgba,scale=iw*0.40:ih*0.40[actor];"
        f"[2:v]format=rgba,scale={width}:{height}[environment];"
        "[0:v][environment]overlay=0:0:shortest=1[world];"
        f"[world][actor]overlay=x={x}:y=H-h-10:shortest=1:"
        "format=auto,format=yuv420p[out]"
    )
    cmd=["ffmpeg","-hide_banner","-loglevel","error","-y",
         "-i",str(source),"-framerate",str(fps),"-i",str(folder/"actor_%05d.png"),
         "-stream_loop","-1","-framerate",str(fps),
         "-i",str(env_folder/"env_%03d.png"),
         "-filter_complex",filters,"-map","[out]","-map","0:a?",
         "-t",str(seconds),"-c:v","libx264","-preset","veryfast",
         "-crf","21","-pix_fmt","yuv420p","-c:a","copy",
         "-movflags","+faststart",str(dest)]
    subprocess.run(cmd,check=True)
    if not dest.exists() or dest.stat().st_size<1000:
        raise RuntimeError("Missing animated character scene")
    return dest
