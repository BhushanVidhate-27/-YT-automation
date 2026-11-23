"""Safe audio cache and FFmpeg loudness mastering shared by EN/HI renderers.

- No music unless a licensed local file is supplied with explicit confirmation.
- Integrated loudness -14 LUFS is a chosen distribution target, NOT an
  official YouTube upload requirement.
- The cache is runner-local unless a separate persistent cache is configured.
"""
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path


def fingerprint(text,provider,voice,settings):
    payload=json.dumps({"text":text,"provider":provider,"voice":voice,
                        "settings":settings},ensure_ascii=False,sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def cached_audio(path,key):
    file=Path(path)
    sidecar=file.with_suffix(file.suffix+".cache.json")
    if not file.exists() or file.stat().st_size<1000 or not sidecar.exists():
        return False
    try:
        return json.loads(sidecar.read_text(encoding="utf-8")).get("sha256")==key
    except (ValueError,OSError):
        return False


def mark_cached(path,key,provider,voice):
    file=Path(path)
    if not file.exists() or file.stat().st_size<1000:
        raise ValueError("Cannot cache missing TTS output")
    file.with_suffix(file.suffix+".cache.json").write_text(
        json.dumps({"sha256":key,"provider":provider,"voice":voice},indent=2),
        encoding="utf-8")


def _music_file():
    music=os.getenv("LICENSED_MUSIC_FILE","").strip()
    if not music:
        return None
    if os.getenv("MUSIC_LICENSE_CONFIRMED","false").lower()!="true":
        raise ValueError("Licensed soundtrack requires MUSIC_LICENSE_CONFIRMED=true")
    source=Path(music).resolve()
    if not source.is_file() or source.stat().st_size<1000:
        raise ValueError("Music file missing or unreadable")
    return source


def mastering_command(video,music,out):
    base=["ffmpeg","-hide_banner","-loglevel","error","-y","-i",str(video)]
    if not music:
        return base+[
            "-map","0:v:0","-map","0:a:0",
            "-c:v","copy",
            "-af","aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
                  "loudnorm=I=-14:TP=-1.5:LRA=11",
            "-ar","48000","-ac","2","-c:a","aac","-b:a","192k",
            "-movflags","+faststart",str(out),
        ]
    filt=(
        "[0:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
        "asplit=2[vox][sc];"
        "[1:a]aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo,"
        "volume=0.13[bed];"
        "[bed][sc]sidechaincompress=threshold=0.03:ratio=6:attack=40:"
        "release=800[ducked];"
        "[ducked][vox]amix=inputs=2:duration=first:dropout_transition=2,"
        "loudnorm=I=-14:TP=-1.5:LRA=11[aout]"
    )
    return base+["-stream_loop","-1","-i",str(music),
        "-filter_complex",filt,"-map","0:v:0","-map","[aout]",
        "-c:v","copy","-c:a","aac","-ar","48000","-ac","2",
        "-b:a","192k","-shortest","-movflags","+faststart",str(out)]


def measure_loudness(video):
    """Measure final audio (not the raw TTS source) using FFmpeg loudnorm."""
    result=subprocess.run(
        ["ffmpeg","-hide_banner","-nostats","-i",str(video),"-vn",
         "-af","loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
         "-f","null","-"],
        text=True,capture_output=True,check=True,timeout=300)
    blocks=re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}",result.stderr,re.S)
    if not blocks:
        raise RuntimeError("No loudnorm measurement returned")
    row=json.loads(blocks[-1])
    return {
        "measured_integrated_lufs":float(row["input_i"]),
        "measured_true_peak_dbtp":float(row["input_tp"]),
        "measured_loudness_range":float(row["input_lra"]),
        "target_integrated_lufs":-14,
        "target_true_peak_dbtp":-1.5,
        "note":"Measured final combined audio; -14 LUFS is a project target, not a YouTube mandate",
    }


def master(video):
    """Apply a finishing pass without reencoding the video stream."""
    movie=Path(video)
    if os.getenv("AUDIO_MASTERING","true").lower()=="false":
        return {"enabled":False,"file":str(movie)}
    music=_music_file()
    temp=movie.with_name(movie.stem+".mastered.mp4")
    subprocess.run(mastering_command(movie,music,temp),
                   check=True,timeout=900)
    if temp.stat().st_size<50000:
        raise ValueError("Mastered video is unexpectedly small")
    os.replace(temp,movie)
    info=measure_loudness(movie)
    info.update({"enabled":True,"music_mixed":music is not None,
                 "voice_source":"existing video audio","sample_rate_hz":48000})
    return info
