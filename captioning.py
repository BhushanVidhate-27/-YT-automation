"""Reusable, renderer-agnostic timed subtitle sidecars.

English uses per-scene TTS durations; Hindi uses existing estimated scene
durations. These are *phrase-timed* SRT captions, not claimed word alignment.
"""
import re
from pathlib import Path
import math
import editorial_profiles as profiles
import production_standards as standards


def timestamp(seconds):
    millis=max(0,round(float(seconds)*1000))
    hours,millis=divmod(millis,3600000)
    minutes,millis=divmod(millis,60000)
    sec,millis=divmod(millis,1000)
    return f"{hours:02d}:{minutes:02d}:{sec:02d},{millis:03d}"


def chunks(text,max_chars=70,scene_seconds=None):
    """Wrap at word boundaries, no more than 42 CPL or 2 lines per cue.

    Cadence cannot be made slower without changing real narration timing; report
    high CPS to humans instead of fabricating inaccurate subtitle timestamps.
    """
    words=re.sub(r"\s+"," ",text.strip()).split()
    if not words:return []
    if scene_seconds is not None:
        required=max(1,math.ceil(scene_seconds/5.2))
        max_chars=min(max_chars,max(25,math.ceil(len(" ".join(words))/required)))
    max_chars=min(80,max(15,int(max_chars)))
    groups=[];group=[]
    for word in words:
        candidate=" ".join(group+[word])
        if group and len(candidate)>max_chars:
            groups.append(group);group=[word]
        else:
            group.append(word)
    if group:groups.append(group)
    wrapped=[]
    for group in groups:
        lines=[""]
        for word in group:
            next_line=(lines[-1]+" "+word).strip()
            if len(next_line)<=profiles.MAX_CAPTION_CPL:
                lines[-1]=next_line
            else:
                if len(lines)>=2:
                    raise ValueError("Caption phrase cannot fit into two lines")
                lines.append(word)
        wrapped.append("\n".join(lines))
    return wrapped


def srt_captions(scenes,durations,max_chars=70):
    if not scenes or len(scenes)!=len(durations):
        raise ValueError("Captions need one narration and duration per scene")
    records=[];offset=0.0
    for scene,seconds in zip(scenes,durations):
        seconds=float(seconds)
        if seconds<=0:raise ValueError("Invalid scene duration")
        parts=chunks(scene,max_chars,seconds)
        if not parts:raise ValueError("Cannot caption empty scene")
        # We approximate phrase boundaries proportionally; these are not words
        # aligned to actual audio and should not be labeled as such.
        weights=[max(1,len(p.replace("\n"," "))) for p in parts]
        total=sum(weights)
        elapsed=0.0
        for part,weight in zip(parts,weights):
            span=seconds*weight/total
            start=offset+elapsed
            end=start+span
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
    content=Path(path).read_text(encoding="utf-8").strip()
    blocks=re.split(r"\n\s*\n",content)
    if not blocks:raise ValueError("SRT lacks timed captions")
    records=[]
    def to_seconds(raw):
        h,m,s,ms=re.split(r"[:,]",raw)
        return int(h)*3600+int(m)*60+int(s)+int(ms)/1000
    last=0.0
    for block in blocks:
        rows=block.splitlines()
        if len(rows)<3:raise ValueError("Incomplete subtitle block")
        match=re.fullmatch(
            r"(\d\d:\d\d:\d\d,\d{3}) --> (\d\d:\d\d:\d\d,\d{3})",rows[1])
        if not match:raise ValueError("Invalid subtitle timecode")
        start,end=to_seconds(match.group(1)),to_seconds(match.group(2))
        if start<last-0.01 or end<=start:
            raise ValueError("SRT timestamps overlap or reverse")
        last=end
        records.append((start,end,rows[2:]))
    if abs(last-float(expected_seconds))>0.15:
        raise ValueError("SRT does not cover audio timeline")
    metrics=profiles.caption_metrics(records)
    metrics.update({"caption_count":len(records),"last_timestamp":round(last,3),
            "timing":"scene-proportional; not word-aligned"})
    return metrics

def ass_time(raw):
    h,m,s,ms=re.split(r"[:,]",raw)
    total=round((int(h)*3600+int(m)*60+int(s))*100+int(ms)/10)
    hours,total=divmod(total,360000)
    minutes,total=divmod(total,6000)
    seconds,cs=divmod(total,100)
    return f"{hours}:{minutes:02}:{seconds:02}.{cs:02}"


def default_style_ass(srt_path, width, height, *, lang="en", punchline_last=False):
    """Readable YouTube-like captions; accent one word within a rare phrase.
    SRT remains untouched; no claim of word-level audio alignment."""
    srt=Path(srt_path)
    dest=srt.with_suffix(".ass")
    size=34 if height>width else 28
    margin=round(height*(.16 if height>width else .065))
    font="Noto Sans Devanagari" if lang=="hi" else "DejaVu Sans"
    header=("[Script Info]\nScriptType: v4.00+\nPlayResX: "+str(width)+"\nPlayResY: "+str(height)+
      "\nWrapStyle: 2\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
      "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"+
      f"Style: Default,{font},{size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,0,0,0,0,100,100,0,0,1,2.0,1.2,2,{round(width*.09)},{round(width*.09)},{margin},1\n\n[Events]\n"+
      "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    rows=re.split(r"\n\s*\n",srt.read_text(encoding="utf-8").strip())
    events=[];last_accent=-100
    def seconds(raw):
        h,m,s,ms=re.split(r"[:,]",raw)
        return int(h)*3600+int(m)*60+int(s)+int(ms)/1000
    for index,row in enumerate(rows):
        lines=row.splitlines()
        if len(lines)<3:raise ValueError("Incomplete caption cue")
        start,end=lines[1].split(" --> ")
        text=r"\N".join(x.replace("\\","／").replace("{","（").replace("}","）") for x in lines[2:])
        span=seconds(end)-seconds(start)
        # Explicit exclamatory cue, or final short punchline; at most one per
        # 10 seconds, and accent only when the existing cue is brief.
        accent=(("!" in lines[-1] or (punchline_last and index==len(rows)-1))
                 and 0.4<=span<=3.0 and seconds(start)-last_accent>=10)
        if accent:
            words=list(re.finditer(r"[^\\\s{}!?।,.:;]+",text))
            eligible=[m for m in words if len(m.group())>=3 and m.group()!="N"]
            if eligible:
                m=eligible[-1]
                text=text[:m.start()]+r"{\fs"+str(round(size*1.16))+r"\b1}"+m.group()+r"{\fs"+str(size)+r"\b0}"+text[m.end():]
                last_accent=seconds(start)
        events.append("Dialogue: 0,"+ass_time(start)+","+ass_time(end)+",Default,,0,0,0,,"+text)
    dest.write_text(header+"\n".join(events)+"\n",encoding="utf-8")
    return dest


def burn_into_video(video_path,srt_path):
    """Optional high-contrast captions inside lower safe area; adds one re-encode."""
    import subprocess
    import os
    output=Path(video_path)
    srt=Path(srt_path)
    if not output.exists() or not srt.exists():
        raise ValueError("Cannot burn captions without video and SRT")
    styled=output.with_name(output.stem+".subtitled.mp4")
    # Use safe known subtitle file generated by this application, not model input.
    escaped=str(srt.resolve()).replace("\\","\\\\").replace(":","\\:")
    font="Noto Sans Devanagari" if "_hi" in srt.stem else "DejaVu Sans"
    cfg=standards.policy()
    height=cfg["height"]
    width=cfg["width"]
    font_size=max(20,round(height*.034))
    margin=profiles.subtitle_margin(height)
    margin_side=round(width*.1)
    style=("FontName="+font+",FontSize="+str(font_size)+",PrimaryColour=&H00FFFFFF,"
           "OutlineColour=&H00000000,BackColour=&H99000000,BorderStyle=3,"
           "Outline=2,Shadow=0,MarginV="+str(margin)+",MarginL="+str(margin_side)+
           ",MarginR="+str(margin_side)+",Alignment=2")
    vf="subtitles='"+escaped+"':force_style='"+style+"'"
    if os.getenv("MANUAL_FULL_PIPELINE")=="true":
        ass=default_style_ass(srt,width,height,lang="hi" if "_hi" in srt.stem else "en")
        vf="ass=\'"+str(ass.resolve()).replace(":", "\\:")+"\'"
    args=["ffmpeg","-hide_banner","-loglevel","error","-y",
          "-i",str(output),"-vf",vf]
    args+=profiles.export_video_args(cfg["fps"],
            "delivery" if width>=1920 else "draft")
    args+=["-c:a","copy","-movflags","+faststart",str(styled)]
    subprocess.run(args,check=True,timeout=5400)
    os.replace(styled,output)
    return output
