"""Reference pacing analysis without copying another creator's expression.

Public YouTube chapter markers are metadata. Actual media analysis requires
an explicitly authorized local source file; the automation never downloads
another creator's video or transcript.
"""
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path


def chapter_summary(description,duration=None):
    stamps=[]
    for line in str(description or "").splitlines():
        match=re.match(r"^\s*(?:(\d{1,2}):)?(\d{1,3}):([0-5]\d)\s+\S",line)
        if not match:
            continue
        hours,minutes,seconds=match.groups()
        value=3600*int(hours or 0)+60*int(minutes)+int(seconds)
        if (duration is None or value<duration) and (not stamps or value>stamps[-1]):
            stamps.append(value)
    if len(stamps)<3 or stamps[0]!=0:
        return {"chapter_count":0,"chapter_pacing_available":False}
    spans=[b-a for a,b in zip(stamps,stamps[1:])]
    if duration and duration>stamps[-1]:
        spans.append(duration-stamps[-1])
    if min(spans)<10:
        return {"chapter_count":0,"chapter_pacing_available":False}
    return {"chapter_count":len(stamps),"chapter_pacing_available":True,
            "mean_chapter_seconds":round(sum(spans)/len(spans),1)}


def licensed_media_path(video_id):
    if os.getenv("REFERENCE_MEDIA_LICENSE_CONFIRMED","false").lower()!="true":
        return None
    root=os.getenv("REFERENCE_MEDIA_ROOT","").strip()
    if not root or not re.fullmatch(r"[A-Za-z0-9_-]{11}",str(video_id)):
        return None
    base=Path(root).resolve()
    path=(base/(video_id+".mp4")).resolve()
    if path.parent!=base or not path.is_file():
        return None
    return path


def media_pacing(path):
    """Measure approximate cuts and frame changes from a licensed reference.

    Sample at four frames/sec, small RGB frames, max 20 minutes.
    No frames, audio, transcript or scene order are retained or reused.
    """
    import numpy as np
    result=subprocess.run(["ffmpeg","-v","error","-t","1200","-i",str(path),
        "-vf","fps=4,scale=96:54,format=rgb24","-an","-f","rawvideo","-"],
        check=True,capture_output=True,timeout=300)
    raw=np.frombuffer(result.stdout,dtype=np.uint8)
    frame_size=96*54*3
    if len(raw)<frame_size*8 or len(raw)%frame_size:
        raise ValueError("Reference media sample too short or incomplete")
    frames=raw.reshape(-1,frame_size).astype(np.int16)
    delta=np.abs(np.diff(frames,axis=0)).mean(axis=1)
    # Abrupt color/shape change is a heuristic cut, not a certified edit detector.
    candidates=np.flatnonzero(delta>20)
    cuts=[]
    for i in candidates:
        if not cuts or i-cuts[-1]>=2:
            cuts.append(int(i))
    seconds=len(frames)/4
    return {"visual_analysis_available":True,"sampled_seconds":seconds,
        "estimated_cuts_per_minute":round(len(cuts)*60/seconds,2),
        "mean_frame_change":round(float(delta.mean()),3),
        "high_motion_fraction":round(float((delta>3).mean()),3),
        "method":"licensed local media; approximate pixel-change cut detection"}


def drive_reference(source, service=None):
    """Fetch only an explicitly designated, licensed Drive file matching the reference ID."""
    if os.getenv("REFERENCE_MEDIA_LICENSE_CONFIRMED","false").lower()!="true":
        return None
    folder=os.getenv("REFERENCE_MEDIA_DRIVE_FOLDER_ID","").strip()
    video_id=str(source.get("video_id",""))
    if not folder or not re.fullmatch(r"[A-Za-z0-9_-]{11}",video_id):
        return None
    from drive_handoff import drive_client,list_children,download_media
    service=service if service is not None else drive_client()
    items=list_children(service,folder,video_id+".mp4")
    matching=[item for item in items if item.get("mimeType")=="video/mp4"
              and str(item.get("size","")).isdigit() and 0<int(item["size"])<=300_000_000]
    if len(matching)!=1:
        return None
    with tempfile.TemporaryDirectory(prefix="licensed-reference-") as tmp:
        path=download_media(service,matching[0]["id"],Path(tmp)/"source.mp4")
        data=media_pacing(path)
        data["method"]="authorized Drive media; approximate pixel-change cut detection"
        return data


def analyze(source):
    try:
        duration=int(source.get("duration_seconds"))
        if duration<=0:
            duration=None
    except (TypeError,ValueError):
        duration=None
    summary=chapter_summary(source.get("description"),duration)
    summary.update({"visual_analysis_available":False,"method":"YouTube metadata only"})
    clip=licensed_media_path(source.get("video_id"))
    if clip:
        try:
            summary.update(media_pacing(clip))
        except (OSError,ValueError,subprocess.SubprocessError):
            summary["media_analysis_error"]="licensed clip analysis failed; metadata fallback"
    elif os.getenv("REFERENCE_MEDIA_DRIVE_FOLDER_ID"):
        try:
            result=drive_reference(source)
            if result:
                summary.update(result)
            else:
                summary["media_analysis_note"]="No unique eligible authorized reference file"
        except Exception as error:
            # Discovery remains useful without Drive media. Never record OAuth or raw service errors.
            summary["media_analysis_error"]="authorized Drive analysis failed: "+type(error).__name__
    return summary
