"""Render one original Pompeii Short. No media generation API or upload."""
import json
import math
import os
import re
import subprocess
from pathlib import Path
from PIL import ImageDraw, ImageFont
from pompeii_crossing_art import draw_scene

SIZE=(720,1280)
FPS=24
BEATS=(
("Imagine this street after rain.", "You can cross without stepping in the water.", "See those blocks? They're the crossing."),
("In Pompeii, the sidewalks sat above the road.", "Raised stones gave pedestrians a path across."),
("Watch the feet.", "From the curb, they step across the raised stones.", "The low part of the street stays below them."),
("Now watch the cart.", "Its wheels can pass through gaps between the stones.", "Wheel ruts still mark some Pompeii streets."),
("Same street. Two paths.", "Over the stones on foot. Between them on wheels."),
)
HEADS=("POMPEII, AFTER RAIN","THE CROSSING","ON FOOT","ON WHEELS","ONE STREET. TWO PATHS.")
SOURCES=(
"https://pompeiisites.org/wp-content/uploads/Pompei-ITA-LR-link.pdf#page=78",
"https://www.pompejiprojektet.se/insula-v-1/documentation-of-insula-v-1/archive-main-documentation/street-vicolo-delle-nozze-dargento/",
)
OUT=Path("pompeii-short")

def synthesize():
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline
    voice=KPipeline(lang_code="a",repo_id="hexgrad/Kokoro-82M")
    pieces=[]
    timing=[]
    samples=0
    for i,beat in enumerate(BEATS):
        start=samples/24000
        captions=[]
        for phrase in beat:
            segment=[]
            for result in voice(phrase,voice="af_heart",speed=1.02):
                segment.append(result.audio.detach().cpu().numpy())
            if not segment:
                raise RuntimeError("Missing narration for "+phrase)
            audio=np.concatenate(segment).astype("float32")
            dur=len(audio)/24000
            captions.append((samples/24000,samples/24000+dur,phrase))
            pieces.extend((audio,np.zeros(3000,dtype="float32")))
            samples+=len(audio)+3000
        timing.append({"scene":i,"start":start,"end":samples/24000,"captions":captions})
    wave=OUT/"narration.wav"
    sf.write(wave,np.concatenate(pieces),24000)
    duration=samples/24000
    if not 29<=duration<=55:
        raise RuntimeError(f"Unexpected narration length {duration:.2f}s")
    return wave,timing,duration

def ts(seconds):
    ms=round(seconds*1000)
    return f"{ms//3600000:02d}:{ms//60000%60:02d}:{ms//1000%60:02d},{ms%1000:03d}"

def caption_lines(draw,txt,font,max_width=545):
    out=[]
    line=""
    for word in txt.split():
        item=f"{line} {word}".strip()
        if line and draw.textlength(item,font=font)>max_width:
            out.append(line)
            line=word
        else:
            line=item
    if line:out.append(line)
    if len(out)>2:
        raise RuntimeError("Caption exceeds two lines: "+txt)
    return out

def clip_frame(scene,local,caption,fonts):
    frame=draw_scene(scene,max(0,min(1,local))).convert("RGB")
    if frame.size!=SIZE:
        raise RuntimeError("Art renderer returned the wrong canvas size")
    draw=ImageDraw.Draw(frame)
    small,bold,large=fonts
    draw.rounded_rectangle((57,155,665,241),radius=16,fill="#101c25")
    draw.text((77,174),HEADS[scene],fill="#ffcc82",font=bold)
    draw.line((77,221,77+int(540*(scene+local)/5),221),fill="#ffcc82",width=4)
    if caption:
        lines=caption_lines(draw,caption,large)
        x1,x2=51,627
        top=962 if len(lines)>1 else 1003
        draw.rounded_rectangle((x1,top,x2,1085),radius=20,fill="#111a24",outline="#394858",width=2)
        for j,line in enumerate(lines):
            width=draw.textlength(line,font=large)
            draw.text(((x1+x2-width)/2,top+15+j*40),line,fill="#fff7e8",font=large)
    return frame

def render():
    OUT.mkdir(exist_ok=True)
    voice,timing,duration=synthesize()
    caps=[cap for row in timing for cap in row["captions"]]
    (OUT/"captions.srt").write_text("\n\n".join(
        f"{i+1}\n{ts(a)} --> {ts(b)}\n{line}" for i,(a,b,line) in enumerate(caps))+"\n",encoding="utf-8")
    fonts=(ImageFont.truetype("DejaVuSans.ttf",23),
           ImageFont.truetype("DejaVuSans-Bold.ttf",31),ImageFont.truetype("DejaVuSans-Bold.ttf",32))
    movie=OUT/"pompeii-two-paths.mp4"
    cmd=["ffmpeg","-v","error","-y","-f","rawvideo","-pixel_format","rgb24","-video_size","720x1280",
         "-framerate",str(FPS),"-i","pipe:0","-i",str(voice),"-map","0:v:0","-map","1:a:0",
         "-c:v","libx264","-profile:v","high","-crf","19","-threads","4","-preset","veryfast",
         "-pix_fmt","yuv420p","-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709",
         "-af","loudnorm=I=-16:TP=-1.5:LRA=7","-c:a","aac","-ar","48000","-b:a","160k",
         "-movflags","+faststart","-shortest",str(movie)]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as process:
        for i in range(math.ceil(duration*FPS)):
            t=i/FPS
            row=next((s for s in timing if s["start"]<=t<s["end"]),timing[-1])
            part=(t-row["start"])/(row["end"]-row["start"])
            caption=next((p for a,b,p in row["captions"] if a<=t<b),"")
            frame=clip_frame(row["scene"],part,caption,fonts)
            if i==int((timing[0]["start"]+1)*FPS):
                frame.save(OUT/"thumbnail.jpg",quality=94)
            process.stdin.write(frame.tobytes())
        process.stdin.close()
        if process.wait(timeout=180)!=0:
            raise RuntimeError("ffmpeg failed")
    probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(movie)],text=True,timeout=30))
    video=next(x for x in probe["streams"] if x["codec_type"]=="video")
    audio=next(x for x in probe["streams"] if x["codec_type"]=="audio")
    actual=float(probe["format"]["duration"])
    if (video["width"],video["height"],video["codec_name"],audio["codec_name"])!=(720,1280,"h264","aac") or abs(actual-duration)>.18:
        raise RuntimeError("Export failed format or timing verification")
    (OUT/"script-and-sources.json").write_text(json.dumps({"title":"Pompeii Had Two Paths in One Street",
        "script":BEATS,"sources":SOURCES,"reference_for_structure_only":"https://www.youtube.com/shorts/WZKDv4oMnrg",
        "duration":round(actual,2),"frame_size":[720,1280],"captions_timed_to_rendered_phrases":True,
        "motion":"original object animation, not copied footage","publication":"none"},ensure_ascii=False,indent=2),encoding="utf-8")
    print("POMPEII_SHORT_READY",round(actual,2),movie.stat().st_size,flush=True)

if __name__=="__main__":
    render()
