"""Narration-aligned visual beats without spending 3x more image quota.

Every source artwork can yield several short editorial shots with distinct
crop/camera treatment. These are camera edits, not newly generated illustrations.
"""
import json
import math
import os
from pathlib import Path

CAMERAS=("push_in","pan_right","pull_out","pan_left","hold")


def expand_shots(images,durations,edits,max_shot_seconds=8.0,min_shot_seconds=3.0):
    if not (len(images)==len(durations)==len(edits)):
        raise ValueError("Images, durations and edits must align")
    pictures=[];lengths=[];shots=[]
    for scene,(image,seconds,edit) in enumerate(zip(images,durations,edits)):
        seconds=float(seconds)
        if seconds<=0:raise ValueError("Scene duration must be positive")
        cuts=max(1,math.ceil(seconds/max_shot_seconds))
        # Do not create unnaturally brief cuts.
        cuts=min(cuts,max(1,int(seconds/min_shot_seconds)))
        for j in range(cuts):
            pictures.append(image)
            lengths.append(seconds/cuts)
            camera=CAMERAS[(scene+j)%len(CAMERAS)]
            shot=dict(edit)
            shot["camera"]=camera
            shot["source_scene"]=scene
            shot["beat"]=j
            shot["shot_type"]=edit.get("shot_type","illustration")
            # Title overlay once per narration segment, not every few seconds.
            if j:shot["overlay_type"]="none";shot["overlay_text"]=""
            shots.append(shot)
    return pictures,lengths,shots


def write_plan(out,language,images,durations,edits):
    path=Path(out)/("shot_plan_"+language+".json")
    _,lengths,shots=expand_shots(images,durations,edits,
        max_shot_seconds=float(os.getenv("MAX_SHOT_SECONDS","8")))
    path.write_text(json.dumps({"language":language,"shot_count":len(shots),
        "mean_shot_seconds":round(sum(lengths)/max(1,len(shots)),2),
        "shots":shots},indent=2,ensure_ascii=False))
    return len(shots)
