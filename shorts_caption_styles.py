"""Mobile-first Shorts captions, styled from the unchanged phrase-timed SRT."""
from pathlib import Path
import re
import textwrap

PROFILES=("auto","clean","punchline","boxed")
SRT_TIME=re.compile(r"^(\d{2}):(\d{2}):(\d{2}),(\d{3})$")


def parse_cues(source):
    data=Path(source).read_text(encoding="utf-8").strip()
    cues=[]
    for block in re.split(r"\n\s*\n",data):
        lines=block.splitlines()
        if len(lines)<3 or " --> " not in lines[1]:
            raise ValueError("Invalid caption cue")
        start,end=lines[1].split(" --> ",1)
        def milliseconds(raw):
            match=SRT_TIME.fullmatch(raw)
            if not match:
                raise ValueError("Invalid caption timestamp")
            h,m,s,ms=map(int,match.groups())
            return ((h*60+m)*60+s)*1000+ms
        start,end=milliseconds(start),milliseconds(end)
        if end<=start or (cues and start<cues[-1][1]):
            raise ValueError("Caption cues must have increasing, nonoverlapping timestamps")
        cues.append((start,end," ".join(lines[2:]).strip()))
    return cues


def select_profile(profile,title,cues):
    if profile not in PROFILES:
        raise ValueError("SHORTS_CAPTION_STYLE must be auto, clean, punchline or boxed")
    if profile!="auto":
        return profile
    if "?" in title or cues[-1][2].endswith("!"):
        return "punchline"
    dense=sum(len(cue[2])>=44 for cue in cues)
    return "boxed" if dense*2>=len(cues) else "clean"


def ass_time(ms):
    centis=(ms+5)//10
    sec,cs=divmod(centis,100)
    minute,s=divmod(sec,60)
    h,m=divmod(minute,60)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def ass_text(text):
    # Neutralize ASS markup in narration. Preserve optimized word-boundary wrapping
    # for the portrait region and allow libass to shape Devanagari as a phrase.
    text=text.translate(str.maketrans({"\\":"＼","{":"｛","}":"｝"}))
    words=textwrap.wrap(text,width=32,break_long_words=False,break_on_hyphens=False)
    return r"\N".join(words) if 0<len(words)<=2 else text


def write_styled_captions(source,destination,*,lang,profile="auto",title=""):
    cues=parse_cues(source)
    selected=select_profile(profile,title,cues)
    font="Noto Sans Devanagari" if lang=="hi" else "Noto Sans"
    border=3 if selected=="boxed" else 1
    # Asymmetric margins leave room for the right-side buttons and lower app UI.
    def style(name,size,colour,bold=0):
        return (f"Style: {name},{font},{size},{colour},&H00FFFFFF,&H00121212,&H38000000,"
                f"{bold},0,0,0,100,100,0,0,{border},3,0,2,64,144,214,1")
    header=[
        "[Script Info]","ScriptType: v4.00+","PlayResX: 720","PlayResY: 1280",
        "ScaledBorderAndShadow: yes","WrapStyle: 0","",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        style("Narration",34,"&H00FFFFFF"),style("Payoff",41,"&H006CDCFF",-1),"",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for i,(start,end,caption) in enumerate(cues):
        emphasis=selected=="punchline" and i==len(cues)-1
        label="Payoff" if emphasis else "Narration"
        header.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},{label},,0,0,0,,{ass_text(caption)}")
    Path(destination).write_text("\n".join(header)+"\n",encoding="utf-8")
    return selected
