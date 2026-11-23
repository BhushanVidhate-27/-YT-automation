"""Reusable, renderer-agnostic timed subtitle sidecars.

English uses per-scene TTS durations; Hindi uses existing estimated scene
durations. These are *phrase-timed* SRT captions, not claimed word alignment.
"""
import re
from pathlib import Path


def timestamp(seconds):
    millis=max(0,round(float(seconds)*1000))
    hours,millis=divmod(millis,3600000)
    minutes,millis=divmod(millis,60000)
    sec,millis=divmod(millis,1000)
    return f"{hours:02d}:{minutes:02d}:{sec:02d},{millis:03d}"


def chunks(text,max_chars=68):
    words=re.sub(r"\s+"," ",text.strip()).split()
    chunks=[];current=[]
    for word in words:
        if current and len(" ".join(current+[word]))>max_chars:
            chunks.append(" ".join(current))
            current=[word]
        else:
            current.append(word)
    if current:chunks.append(" ".join(current))
    return chunks or [""]


def srt_captions(scenes,durations,max_chars=68):
    if not scenes or len(scenes)!=len(durations):
        raise ValueError("Captions need one narration and duration per scene")
    records=[];offset=0.0
    for scene,seconds in zip(scenes,durations):
        seconds=float(seconds)
        if seconds<=0:raise ValueError("Invalid scene duration")
        parts=chunks(scene,max_chars)
        if not parts or not any(parts):
            raise ValueError("Cannot caption empty scene")
        words=[max(1,len(p)) for p in parts]
        weights=sum(words)
        elapsed=0.0
        for part,weight in zip(parts,words):
            span=seconds*weight/weights
            start=offset+elapsed
            end=offset+elapsed+span
            records.append((start,end,part))
            elapsed+=span
        offset+=seconds
    lines=[]
    for i,(start,end,text) in enumerate(records,1):
        lines += [str(i),timestamp(start)+" --> "+timestamp(end),text,""]
    return "\n".join(lines).rstrip()+"\n"


def save_srt(scenes,durations,destination):
    file=Path(destination)
    file.parent.mkdir(exist_ok=True,parents=True)
    file.write_text(srt_captions(scenes,durations),encoding="utf-8")
    return file


def validate_srt(path,expected_seconds):
    content=Path(path).read_text(encoding="utf-8")
    matches=re.findall(r"(\d\d:\d\d:\d\d,\d{3}) --> (\d\d:\d\d:\d\d,\d{3})",content)
    if not matches:raise ValueError("SRT lacks timed captions")
    def to_seconds(raw):
        h,m,s,ms=re.split(r"[:,]",raw)
        return int(h)*3600+int(m)*60+int(s)+int(ms)/1000
    last=0.0
    for a,b in matches:
        start,end=to_seconds(a),to_seconds(b)
        if start<last-0.01 or end<=start:
            raise ValueError("SRT timestamps overlap or reverse")
        last=end
    if abs(last-float(expected_seconds))>0.15:
        raise ValueError("SRT does not cover audio timeline")
    return {"caption_count":len(matches),"last_timestamp":round(last,3),
            "timing":"scene-proportional; not word-aligned"}
