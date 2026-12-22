"""Opt-in FFmpeg renderer for a validated, human-reviewed director plan."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import wave

from script_cinematography import validate
from script_editor_bridge import approved_handoff, timestamp

FPS = 24
RESOLUTION = {"9:16": (720, 1280), "16:9": (1280, 720)}
MAX_ASSET = 64 * 1024 * 1024
MAX_TOTAL = 512 * 1024 * 1024


def run(args, *, cwd=None, timeout=180):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True,
                          timeout=timeout).stdout


def frames(ms):
    return (ms * FPS + 500) // 1000


def asset(folder, basename):
    variants = [folder / (basename + ext) for ext in (".png", ".mp4")]
    found = [p for p in variants if p.exists() or p.is_symlink()]
    if len(found)!=1 or not found[0].is_file() or found[0].is_symlink():
        raise ValueError(f"supply exactly one regular approved shot asset: {basename}.png or .mp4")
    p=found[0]
    if not 0 < p.stat().st_size <= MAX_ASSET:
        raise ValueError(f"shot asset is empty or exceeds 64 MiB: {basename}")
    return p


def bounded_wave(path, planned_ms):
    if not path.is_file() or path.is_symlink() or path.stat().st_size>MAX_ASSET:
        raise ValueError("supply the matching local audition narration WAV")
    with wave.open(str(path),"rb") as track:
        count=track.getnframes()
        hz=track.getframerate()
        if (not 8_000<=hz<=48_000 or track.getnchannels()!=1 or track.getsampwidth()!=2
                or abs(1000*count/hz-planned_ms)>2):
            raise ValueError("narration audio does not match the measured timeline")


def srt(cues, path):
    chunks=[f"{i}\n{timestamp(a)} --> {timestamp(b)}\n{text}\n"
            for i,(a,b,text) in enumerate(cues,1)]
    path.write_text("\n".join(chunks),encoding="utf-8")


def video_frames(path):
    data=run(["ffprobe","-v","error","-count_frames","-select_streams","v:0",
              "-show_entries","stream=nb_read_frames","-of","json",str(path)],timeout=90)
    rows=json.loads(data)["streams"]
    if len(rows)!=1 or not str(rows[0].get("nb_read_frames","")).isdigit():
        raise ValueError("could not verify rendered frame count")
    return int(rows[0]["nb_read_frames"])


def render(envelope, asset_folder, audio, output, *, resolution=None):
    result=validate(envelope)
    if result["timing_basis"]!="measured":
        raise ValueError("generate a measured audition first; do not render guessed timing")
    lang=result["language"]
    report=approved_handoff(envelope)
    output=Path(output).resolve()
    if output.suffix!=".mp4" or output.exists() or not output.parent.is_dir():
        raise ValueError("destination must be a new MP4 within an existing output folder")
    if len(result["shots"])>160 or result["runtime_ms"]>600_000:
        raise ValueError("preview render limit is 160 shots and 10 minutes")
    audio=Path(audio).absolute()
    bounded_wave(audio,result["runtime_ms"])
    folder=Path(asset_folder).absolute()
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError("provide a regular shot asset directory")
    inputs=[]
    for sh in result["shots"]:
        name=f"{sh['scene']}-{sh['shot']:02d}"
        file=asset(folder,name)
        if sh["changes"] and file.suffix==".png":
            raise ValueError(f"{name} has planned in-frame motion; provide a motion clip, not a still")
        inputs.append(file)
    if sum(p.stat().st_size for p in inputs)>MAX_TOTAL:
        raise ValueError("total shot assets exceed 512 MiB")
    count=frames(result["runtime_ms"])
    width,height=resolution or RESOLUTION[result["frame_format"]]
    prefix=["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-filter_threads","1"]
    fitted=f"scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1,fps={FPS}"
    with tempfile.TemporaryDirectory(prefix="shot-preview-",dir=output.parent) as tmp:
        root=Path(tmp)
        paths=[]
        for i,(sh,file) in enumerate(zip(result["shots"],inputs)):
            n=frames(sh["end_ms"])-frames(sh["start_ms"])
            clip=root/f"part_{i:03}.mp4"
            prefix_input=(["-f","image2","-pattern_type","none","-loop","1","-framerate",str(FPS)]
                          if file.suffix==".png" else ["-f","mov","-enable_drefs","0"])
            run(prefix+["-protocol_whitelist","file,pipe"]+prefix_input+["-i",str(file),"-map","0:v:0","-an","-vf",fitted,
                "-frames:v",str(n),"-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p",
                "-threads","2",str(clip)])
            if video_frames(clip)!=n:
                raise ValueError(f"motion asset {file.name} ends before its planned cut")
            paths.append(f"file '{clip.name}'\n")
        (root/"parts.txt").write_text("".join(paths),encoding="utf-8")

        rows=report["preview_handoff"]["scenes"]
        spans=envelope["audition_report"]["lines"][lang]
        captions=[(span["start_ms"],span["end_ms"],row["caption_source"][lang])
                  for span,row in zip(spans,rows)]
        staging=[(span["start_ms"],span["end_ms"],row["required_on_screen_label"][lang])
                 for span,row in zip(spans,rows) if row["required_on_screen_label"]]
        srt(captions,root/"captions.srt")
        vf="subtitles=captions.srt:force_style='FontName=Noto Sans Devanagari,FontSize=18,Alignment=2,MarginV=44,Outline=2'"
        if staging:
            srt(staging,root/"staging.srt")
            vf+=",subtitles=staging.srt:force_style='FontName=Noto Sans Devanagari,FontSize=13,Alignment=8,MarginV=20,Outline=2'"
        movie=root/"preview.mp4"
        run(prefix+["-f","concat","-safe","1","-i","parts.txt","-i",str(audio),"-map","0:v:0","-map","1:a:0",
                    "-vf",vf,"-frames:v",str(count),"-af","apad","-t",f"{count/FPS:.9f}",
                    "-c:v","libx264","-preset","fast","-threads","2","-pix_fmt","yuv420p",
                    "-c:a","aac","-b:a","128k","-movflags","+faststart",str(movie)],cwd=root)
        if video_frames(movie)!=count:
            raise ValueError("final cut doesn't match the planned frame count")
        movie.replace(output)
    return {**result,"stage":"rendered_shot_preview","rendered_frames":count,"render_fps":FPS,
            "output":output.name,"captions_burned":True,"staging_labels_burned":bool(staging)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("project",type=Path,help="artifact directory containing envelope.json, assets/, audition/")
    p.add_argument("destination",type=Path,help="new output directory")
    a=p.parse_args()
    envpath=a.project/"envelope.json"
    if envpath.is_symlink() or envpath.stat().st_size>1_000_000:
        raise SystemExit("bad render envelope")
    env=json.loads(envpath.read_text(encoding="utf-8"))
    lang=env.get("shot_timing",{}).get("language")
    if lang not in {"en","hi"}:
        raise SystemExit("expected an English or Hindi shot plan")
    a.destination.mkdir(parents=True,exist_ok=False)
    try:
        result=render(env,a.project/"assets",a.project/"audition"/f"narration_{lang}.wav",
                      a.destination/"shot-preview.mp4")
    except (ValueError, OSError, subprocess.SubprocessError, wave.Error) as e:
        if isinstance(e,subprocess.CalledProcessError):
            raise SystemExit("FFmpeg could not render a shot asset or caption; check the project inputs.") from None
        raise SystemExit(str(e)) from None
    (a.destination/"shot-render-report.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()
