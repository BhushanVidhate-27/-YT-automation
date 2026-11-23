"""Shared editorial geometry and delivery contract for all video backends.

The production renderer currently supports 16:9. Vertical is a documented
future profile and MUST NOT be applied by cropping existing 16:9 graphics.
"""
import math
from pathlib import Path

HORIZONTAL={"left":0.10,"right":0.10,"top":0.10,"bottom":0.15}
VERTICAL={"left":0.12,"right":0.15,"top":0.15,"bottom":0.30}
TARGET_HARD_CUT_PERCENT=90
MAX_CAPTION_LINES=2
MAX_CAPTION_CPL=42
TARGET_CAPTION_CPS=20


def safe_bounds(width,height,orientation="16:9"):
    margins={"16:9":HORIZONTAL,"9:16":VERTICAL}.get(orientation)
    if margins is None:
        raise ValueError("Unsupported safe-zone orientation")
    if width<=0 or height<=0:raise ValueError("Invalid frame dimensions")
    return (round(width*margins["left"]),
            round(height*margins["top"]),
            round(width*(1-margins["right"])),
            round(height*(1-margins["bottom"])))


def validate_text_box(box,width,height,orientation="16:9"):
    left,top,right,bottom=safe_bounds(width,height,orientation)
    x1,y1,x2,y2=box
    if not (left<=x1<x2<=right and top<=y1<y2<=bottom):
        raise ValueError("Essential typography outside "+orientation+" text-safe bounds")
    return True


def lower_third_box(width,height):
    """Horizontal-only lower-third, safely above burned captions and UI rails."""
    if abs(width/height-16/9)>0.015:
        raise ValueError("Lower-third template is horizontal only")
    rect=(round(width*.12),round(height*.60),
          round(width*.73),round(height*.72))
    validate_text_box(rect,width,height)
    return rect


def subtitle_margin(height,orientation="16:9"):
    # ASS subtitle MarginV is measured from the bottom of the video.
    return round(height*(0.15 if orientation=="16:9" else 0.30))


def export_video_args(fps=24,quality="draft"):
    """Compatible SDR flags shared by CPU renderers. Does not change source FPS."""
    if quality not in ("draft","delivery"):raise ValueError("Invalid quality profile")
    fps=int(fps)
    if not 20<=fps<=60:raise ValueError("Unsupported FPS")
    return ["-c:v","libx264","-profile:v","high",
            "-preset","veryfast" if quality=="draft" else "medium",
            "-crf","23" if quality=="draft" else "20",
            "-g",str(max(1,fps//2)),"-bf","2","-flags","+cgop",
            "-pix_fmt","yuv420p",
            "-color_range","tv",
            "-colorspace","bt709","-color_primaries","bt709",
            "-color_trc","bt709"]


def caption_metrics(cues,limit_cpl=MAX_CAPTION_CPL,limit_cps=TARGET_CAPTION_CPS):
    """Verify subtitle geometry, report reading-speed exceptions without falsifying timing."""
    if not cues:raise ValueError("Captions must have content")
    warnings=[];peak=0.0
    for index,(start,end,lines) in enumerate(cues,1):
        duration=float(end)-float(start)
        if duration<=0:raise ValueError("Invalid subtitle duration")
        if not (1<=len(lines)<=MAX_CAPTION_LINES):
            raise ValueError("Subtitle must have one or two lines")
        if any(len(line)>limit_cpl for line in lines):
            raise ValueError("Caption exceeds "+str(limit_cpl)+" characters per line")
        cps=sum(len(s) for s in lines)/duration
        peak=max(peak,cps)
        if cps>limit_cps:
            warnings.append({"cue":index,"cps":round(cps,1),
                             "reason":"Speech is faster than comfortable caption reading"})
    return {"cues":len(cues),"max_cps":round(peak,2),
            "cps_target":limit_cps,"cps_warnings":warnings,
            "max_lines":MAX_CAPTION_LINES,"max_cpl":limit_cpl,
            "human_review_recommended":bool(warnings)}


def transition_policy(edits):
    """Default to cuts; chapter exceptions are declarative until renderer supports fade."""
    if not edits:return {"hard_cut_fraction":1,"transition_count":0}
    cuts=sum(1 for e in edits if e.get("transition","cut")=="cut")
    ratio=cuts/len(edits)
    if ratio<0.85:raise ValueError("Too many non-cut transitions")
    for e in edits:
        if e.get("transition","cut") not in ("cut","fade"):
            raise ValueError("Unsupported transition")
        if e.get("transition")=="fade" and e.get("shot_type")!="chapter":
            raise ValueError("Dissolves only allowed for chapter transitions")
    return {"hard_cut_fraction":round(ratio,3),"transition_count":len(edits)-cuts}
