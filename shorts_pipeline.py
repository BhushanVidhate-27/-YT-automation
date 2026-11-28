"""Portrait-native, mechanism-driven preview renderer. No LLM, stock or image API."""
import argparse
import json
import math
import os
import subprocess
import textwrap
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont
from captioning import timestamp, validate_srt

WIDTH, HEIGHT, FPS, RATE = 720, 1280, 24, 24000
BG, INK, MUTED = "#0c1823", "#e8f6fa", "#98b5c2"
TEAL, WATER, GOLD = "#63e7e4", "#216c7b", "#ffd188"
STATES = ("hook","normal","reveal","threshold","prime","drain","break","compare","payoff")
ROOT = Path(__file__).resolve().parent


def load_episode():
    # Only a verified mechanism with a renderer is eligible. No free-form AI claims.
    data=json.loads((ROOT/"episodes/siphon-cup.json").read_text(encoding="utf-8"))
    if data.get("renderer")!="siphon_cup_v1" or data.get("language")!="en":
        raise ValueError("Unsupported reviewed mechanism")
    if tuple(b["state"] for b in data["beats"])!=STATES or not data["sources"]:
        raise ValueError("Episode missing required mechanism beats or sources")
    if any(not b["narration"].strip() or len(b["narration"])>92 for b in data["beats"]):
        raise ValueError("Beat narration must fit a mobile caption")
    return data


def font(size,bold=False):
    filename="DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    for path in (Path("/usr/share/fonts/truetype/dejavu")/filename,
                 Path("/usr/share/fonts/truetype/noto")/("NotoSans-Bold.ttf" if bold else "NotoSans-Regular.ttf")):
        if path.exists():
            return ImageFont.truetype(str(path),size)
    return ImageFont.truetype(filename,size)


# Font loading is cached: rendering thousands of frames should not reopen font files.
from functools import lru_cache
font=lru_cache(maxsize=16)(font)


def lerp(a,b,p):
    return a+(b-a)*max(0,min(1,p))


def state_at(state,p):
    """Water surface y; tube fill fraction; reveal, pour and flow flags.
    Coordinates are diagrammatic, not a quantitative hydraulic simulation.
    """
    p=max(0,min(1,p))
    if state=="hook":
        return lerp(470,775,p),1,False,False,p<.98
    if state=="normal":
        return lerp(775,625,p),0,False,True,False
    if state=="reveal":
        return 625,unprimed_fill(625),True,False,False
    if state=="threshold":
        y=lerp(625,475,p)
        return y,unprimed_fill(y),True,True,False
    if state=="prime":
        return lerp(475,485,p),lerp(unprimed_fill(475),1,p),True,False,p>.96
    if state=="drain":
        return lerp(485,775,p),1,True,False,True
    if state=="break":
        return lerp(775,785,p),1-max(0,(p-.2)/.8),True,False,p<.96
    if state=="compare":
        return (625 if p<.5 else lerp(475,780,(p-.5)*2)),(unprimed_fill(625) if p<.5 else 1),True,False,p>=.5 and p<.99
    if state=="payoff":
        return 785,0,True,False,False
    raise ValueError("Unknown state "+state)


def tube_path():
    # Inlet starts near the cup floor; outlet is below the cup floor.
    points=[(280,777),(280,550)]
    points += [(350+70*math.cos(math.pi+i*math.pi/40),
                550+70*math.sin(math.pi+i*math.pi/40)) for i in range(41)]
    points += [(420,920)]
    return points


def unprimed_fill(y):
    # Communicating vessels: before priming, the water in the rising leg
    # sits at the same elevation as the cup's water.
    rise=227
    arc=math.pi*70
    total=rise+arc+370
    if y>=550:
        length=max(0,777-y)
    elif y>=480:
        length=rise+70*math.asin((550-y)/70)
    else:
        length=rise+arc/2
    return length/total


def prefix_path(points,fraction):
    lengths=[math.hypot(b[0]-a[0],b[1]-a[1]) for a,b in zip(points,points[1:])]
    left=sum(lengths)*max(0,min(1,fraction))
    out=[points[0]]
    for a,b,n in zip(points,points[1:],lengths):
        if n<1e-6:
            continue
        if left>=n:
            out.append(b)
            left-=n
        else:
            out.append((lerp(a[0],b[0],left/n),lerp(a[1],b[1],left/n)))
            break
    return out


def dashed(draw,a,b,y,color):
    for x in range(a,b,18):
        draw.line((x,y,min(b,x+10),y),fill=color,width=2)


def centered(draw,text,y,f,color,left=60,right=610):
    bounds=draw.textbbox((0,0),text,font=f)
    draw.text(((left+right-bounds[2]+bounds[0])/2,y),text,font=f,fill=color)


def draw_frame(beat,p,index,total):
    state=beat["state"]
    y,fill,reveal,pour,flow=state_at(state,p)
    image=Image.new("RGB",(WIDTH,HEIGHT),BG)
    d=ImageDraw.Draw(image)
    for gx in range(48,WIDTH,48):
        d.line((gx,320,gx,965),fill="#132633",width=1)
    for gy in range(330,965,48):
        d.line((40,gy,650,gy),fill="#132633",width=1)
    d.text((58,85),"EVERYDAY PHYSICS",font=font(19,True),fill=TEAL)
    d.text((58,118),f"MECHANISM 01  /  {index+1:02d}",font=font(17),fill=MUTED)
    for k,line in enumerate(beat["heading"].splitlines()):
        d.text((55,170+k*60),line,font=font(50,True),fill=INK)
    d.line((58,310,605,310),fill="#345566",width=2)
    # Cross section; liquid is clipped to the cup interior.
    d.rounded_rectangle((108,390,577,802),radius=24,fill="#172d3b",outline="#648794",width=3)
    # Leave the top open visually. The rim and floor provide depth cues.
    d.rectangle((117,385,568,410),fill=BG)
    if y<782:
        d.rectangle((124,int(y),561,781),fill=WATER)
        wave=[(x,y+2.5*math.sin(x*.045+p*15)) for x in range(125,562,5)]
        d.line(wave,fill=TEAL,width=3)
    d.line((112,400,112,780,130,798,555,798,574,780,574,400),
           fill=INK,width=4,joint="curve")
    d.line((99,398,145,398),fill=INK,width=5)
    d.line((539,398,586,398),fill=INK,width=5)
    # Collection tray below the outlet, giving visible payoff to the flow.
    d.line((205,928,205,968,492,968,492,928),fill="#527b88",width=3)
    if state in ("hook","drain","break","compare","payoff"):
        depth=round(25*(p if state in ("hook","drain") else (1 if state in ("break","payoff") else max(0,(p-.5)*2))))
        if depth:
            d.rectangle((210,965-depth,487,965),fill=WATER)
    if reveal:
        points=tube_path()
        d.line(points,fill="#90b4bd",width=27,joint="curve")
        d.line(points,fill=BG,width=19,joint="curve")
        if fill>0:
            # Once air enters the inlet, the remaining water drains toward
            # the lower outlet instead of disappearing from the outlet first.
            filled=prefix_path(list(reversed(points)) if state=="break" else points,fill)
            d.line(filled,fill=TEAL,width=12,joint="curve")
        if state in ("reveal","threshold","prime","compare"):
            dashed(d,124,560,480,GOLD)
            d.text((128,444),"BEND HEIGHT",font=font(18,True),fill=GOLD)
        if state in ("prime","drain"):
            for dy in (610,685,760,835):
                yy=dy+(p*55)%55
                if yy<910:
                    d.polygon([(413,yy),(427,yy),(420,yy+12)],fill=INK)
        if state=="break":
            yy=lerp(770,590,p)
            d.ellipse((275,yy-5,285,yy+5),fill=INK)
    else:
        # Opaque central pillar hides the tube only before the deliberate reveal.
        d.rounded_rectangle((250,477,449,797),radius=28,fill="#223c49",outline="#547780",width=3)
        d.rectangle((259,765,440,795),fill="#223c49")
        d.rectangle((408,799,432,814),fill=BG)
    if state=="compare":
        d.text((128,346),"BELOW: HOLDS" if p<.5 else "ABOVE: DRAINS",font=font(23,True),fill=GOLD)
    if pour:
        d.line((168,330,168,max(405,int(y))),fill=TEAL,width=6)
    if flow:
        start=814 if not reveal else 920
        for j in range(4):
            yy=start+((p*180+j*26)%max(14,958-start))
            d.line((420,yy,420,min(965,yy+12)),fill=TEAL,width=6)
    # Actual spoken sentence, not generic repeated subtitles. Keep away from
    # bottom UI and right-side controls on Shorts.
    d.rounded_rectangle((53,995,615,1129),radius=17,fill="#101f2c",outline="#274553",width=2)
    lines=textwrap.wrap(beat["narration"],width=33)
    f=font(28,True)
    if len(lines)>3:
        raise ValueError("Caption exceeds three mobile lines")
    for k,line in enumerate(lines):
        centered(d,line,1010+k*35,f,INK)
    for k in range(total):
        x=58+k*60
        d.rounded_rectangle((x,1164,x+46,1169),radius=2,fill=TEAL if k<=index else "#34515f")
    return image


def probe(path):
    return json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams",
        "-show_format","-of","json",str(path)],text=True))


def verify(path,seconds,*,width=WIDTH,height=HEIGHT,fps=FPS):
    info=probe(path)
    video=next(s for s in info["streams"] if s["codec_type"]=="video")
    audio=next(s for s in info["streams"] if s["codec_type"]=="audio")
    duration=float(info["format"]["duration"])
    if (video["width"],video["height"],video["codec_name"],audio["codec_name"])!=(width,height,"h264","aac"):
        raise ValueError("Wrong portrait video or audio format")
    if video.get("pix_fmt")!="yuv420p" or video.get("profile")!="High":
        raise ValueError("Wrong H264 output profile")
    if any(video.get(k)!="bt709" for k in ("color_space","color_primaries","color_transfer")):
        raise ValueError("Missing SDR color metadata")
    numerator,denominator=map(int,video["avg_frame_rate"].split("/"))
    if abs(numerator/denominator-fps)>.05 or abs(duration-seconds)>.12:
        raise ValueError("Audio / frame timing mismatch")
    if path.stat().st_size<1000:
        raise ValueError("Empty output")
    return {"seconds":round(duration,3),"width":width,"height":height,"fps":fps,
            "video_codec":"h264","audio_codec":"aac","color_space":"bt709"}


def synthesize(beats, *, lang="en"):
    from kokoro import KPipeline
    # The default Hindi voice speaks slowly relative to five-second action beats.
    lang_code, voice_name, speed = {"en": ("a", "af_heart", 1.0),
                                   "hi": ("h", "hf_alpha", 1.12)}[lang]
    voice=KPipeline(lang_code=lang_code, device="cpu")
    for index,beat in enumerate(beats):
        samples = synthesize_beat(voice, beat["narration"], voice_name, speed)
        if lang == "hi" and len(samples) > 6.1 * RATE:
            # Leave some headroom below 5 s at the edit's maximum 1.25x retiming.
            faster = synthesize_beat(voice, beat["narration"], voice_name, 1.24)
            if 0 < len(faster) < len(samples):
                samples = faster
        if not len(samples):
            raise RuntimeError("No speech for beat "+str(index+1))
        if not np.isfinite(samples).all() or np.max(np.abs(samples))<1e-4:
            raise RuntimeError("Invalid speech")
        print(f"Narration beat {index+1}/{len(beats)}",flush=True)
        yield samples


def synthesize_beat(pipeline, text, name, speed):
    chunks = [np.asarray(chunk, dtype=np.float32) for _, _, chunk in
              pipeline(text, voice=name, speed=speed) if chunk is not None]
    return np.concatenate(chunks) if chunks else np.empty(0, dtype=np.float32)


def render(episode,out,samples,*,width=WIDTH,height=HEIGHT,fps=FPS,test=False):
    out=Path(out)
    out.mkdir(parents=True,exist_ok=True)
    beats=episode["beats"]
    samples=list(samples)
    if len(samples)!=len(beats) or RATE%fps:
        raise ValueError("One audio clip per beat and integer samples/frame required")
    step=RATE//fps
    frames=[]
    padded=[]
    for clip in samples:
        clip=np.asarray(clip,dtype=np.float32).reshape(-1)
        if len(clip)==0 or not np.isfinite(clip).all():
            raise ValueError("Invalid audio clip")
        n=math.ceil((len(clip)+int(.10*RATE))/step)
        frames.append(n)
        padded.append(np.pad(clip,(0,n*step-len(clip))))
    seconds=sum(frames)/fps
    if not test and not 24<=seconds<=59.5:
        raise ValueError(f"Short duration {seconds:.1f}s outside 24–59.5s; revise script, do not pad")
    wav=out/"narration.wav"
    sf.write(wav,np.concatenate(padded),RATE)
    srt=[]; timeline=[]; offset=0
    for i,(beat,n) in enumerate(zip(beats,frames)):
        start=offset/fps
        offset+=n
        end=offset/fps
        srt.extend([str(i+1),timestamp(start)+" --> "+timestamp(end),
                    "\n".join(textwrap.wrap(beat["narration"],width=42)),""])
        timeline.append({"state":beat["state"],"start":start,"end":end,"frames":n,"narration":beat["narration"]})
    (out/"captions.srt").write_text("\n".join(srt)+"\n",encoding="utf-8")
    # Render all frames from actual state transitions, streaming directly to FFmpeg.
    dest=out/"short_en.mp4"
    cmd=["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24",
         "-s",f"{width}x{height}","-r",str(fps),"-i","pipe:0","-i",str(wav),
         "-map","0:v:0","-map","1:a:0","-vf","scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709",
         "-c:v","libx264","-profile:v","high","-preset","veryfast","-crf","19",
         "-color_range","tv","-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709",
         "-bsf:v","h264_metadata=video_full_range_flag=0:colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1",
         "-af","loudnorm=I=-14:TP=-1.5:LRA=11","-c:a","aac","-ar","48000","-ac","2","-b:a","128k",
         "-movflags","+faststart+write_colr",str(dest)]
    with (out/"ffmpeg.log").open("wb") as errors:
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stderr=errors)
        try:
            for i,(beat,n) in enumerate(zip(beats,frames)):
                for k in range(n):
                    frame=draw_frame(beat,k/max(1,n-1),i,len(beats))
                    if (width,height)!=(WIDTH,HEIGHT):
                        frame=frame.resize((width,height),Image.Resampling.LANCZOS)
                    proc.stdin.write(frame.tobytes())
                print(f"Rendered beat {i+1}/{len(beats)} ({n/fps:.2f}s)",flush=True)
            proc.stdin.close()
            if proc.wait(timeout=180):
                raise RuntimeError("FFmpeg failed; inspect ffmpeg.log")
        except BaseException:
            proc.kill()
            proc.wait()
            raise
    report=verify(dest,seconds,width=width,height=height,fps=fps)
    report.update({"episode":episode["id"],"renderer":episode["renderer"],
        "language":"en","sources":episode["sources"],"timeline":timeline,
        "voice":"synthetic test tone" if test else "Kokoro af_heart",
        "test_only":test,"human_visual_review_required":True,
        "publication":"drive preview only; no READY.json or YouTube upload"})
    (out/"short_report.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    if not test:
        validate_srt(out/"captions.srt",seconds)
    # A contact sheet lets a human check semantics before approving new mechanisms.
    sheet=Image.new("RGB",(720,1280),BG)
    for i,beat in enumerate(beats):
        thumb=draw_frame(beat,.60,i,len(beats)).resize((240,426),Image.Resampling.LANCZOS)
        sheet.paste(thumb,((i%3)*240,(i//3)*426))
    sheet.save(out/"contact.jpg",quality=90)
    return report


def deliver_preview(out,run_id):
    from drive_handoff import drive_client,create_folder,upload_file
    if not run_id.isdigit():
        raise ValueError("Invalid run ID")
    out=Path(out)
    report=json.loads((out/"short_report.json").read_text())
    if report.get("test_only") or report.get("language")!="en":
        raise ValueError("Synthetic tests cannot be delivered")
    verify(out/"short_en.mp4",report["seconds"])
    service=drive_client()
    folder=create_folder(service,os.environ["GOOGLE_DRIVE_FOLDER_ID"],"short_preview_"+run_id)
    for name in ("short_en.mp4","short_report.json","captions.srt","contact.jpg"):
        upload_file(service,folder,out/name)
    print("Drive preview: https://drive.google.com/drive/folders/"+folder,flush=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",default="short_output")
    parser.add_argument("--deliver-run-id")
    args=parser.parse_args()
    episode=load_episode()
    render(episode,args.out,synthesize(episode["beats"]))
    if args.deliver_run_id:
        deliver_preview(args.out,args.deliver_run_id)


if __name__=="__main__":
    main()
