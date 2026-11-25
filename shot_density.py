"""Narration-aligned edit schedule and reusable source-frame policy.

A source illustration can be reused as multiple differently framed *shots*,
not distinct AI frames. Visual variation and original image count are reported
separately to avoid misrepresenting a slideshow as native animation.
"""
import json
import math
import os
from pathlib import Path

import production_standards as standards

CAMERAS=standards.CAMERAS


def _cameras(scene,beat,last_camera):
    """Cycle trusted moves; no two consecutive cuts have the same camera."""
    preferred=CAMERAS[(scene+beat)%len(CAMERAS)]
    if preferred==last_camera:
        preferred=CAMERAS[(scene+beat+1)%len(CAMERAS)]
    return preferred


def _cut_count(seconds,ideal,max_length,min_length):
    """Choose a cut count nearest the target length without clips < min length."""
    if seconds<=min_length:
        return 1  # preserve short spoken hooks
    upper=max(1,math.floor(seconds/min_length))
    lower=max(1,math.ceil(seconds/max_length))
    if lower>upper:
        # Tiny final remainder can occur near a boundary: prefer no >max shots.
        return lower
    desired=max(1,round(seconds/ideal))
    return max(lower,min(upper,desired))


def expand_shots(images,durations,edits,max_shot_seconds=None,min_shot_seconds=None):
    cfg=standards.policy()
    if os.getenv("EXPLAINER_MODE","false").lower()=="true":
        from explainer_editorial import sentence_timeline
        return sentence_timeline(images,durations,edits,cfg["fps"])
    maximum=cfg["max_shot_seconds"] if max_shot_seconds is None else float(max_shot_seconds)
    minimum=cfg["min_shot_seconds"] if min_shot_seconds is None else float(min_shot_seconds)
    # Minimum cuts per minute is enforceable even if max_shot_seconds is relaxed.
    strict_max=min(maximum,60.0/cfg["min_shots_per_minute"])
    ideal=60.0/cfg["target_shots_per_minute"]
    if not (len(images)==len(durations)==len(edits)):
        raise ValueError("Images, durations and edits must align")
    if not images:raise ValueError("No source illustrations")
    pictures=[];lengths=[];shots=[];last_camera=None;elapsed=0.0
    for scene,(image,seconds,edit) in enumerate(zip(images,durations,edits)):
        seconds=float(seconds)
        if seconds<=0:raise ValueError("Scene duration must be positive")
        cuts=_cut_count(seconds,ideal,strict_max,minimum)
        for j in range(cuts):
            pictures.append(image)
            lengths.append(seconds/cuts)
            camera="hold" if os.getenv("EXPLAINER_MODE","false").lower()=="true" and j==0 else _cameras(scene,j,last_camera)
            last_camera=camera
            shot=dict(edit)
            shot["camera"]=camera
            shot["source_scene"]=scene
            shot["beat"]=j
            shot["source_asset"]=str(image)
            shot["start_seconds"]=round(elapsed,3)
            shot["duration_seconds"]=round(seconds/cuts,3)
            shot["end_seconds"]=round(elapsed+seconds/cuts,3)
            elapsed+=seconds/cuts
            shot["shot_type"]=edit.get("shot_type","illustration")
            if j:
                shot["transition"]="cut"
                shot["overlay_type"]="none"
                shot["overlay_text"]=""
            shots.append(shot)
    standards.validate_timeline(lengths,shots)
    return pictures,lengths,shots


def write_plan(out,language,images,durations,edits):
    """Save ACTUAL rendered shot list; never expand an already expanded timeline."""
    if not (len(images)==len(durations)==len(edits)):
        raise ValueError("Shot-plan arrays differ")
    stats=standards.validate_timeline(durations,edits)
    path=Path(out)/("shot_plan_"+language+".json")
    path.write_text(json.dumps({"language":language,**stats,
        "mean_shot_seconds":round(sum(durations)/len(durations),2),
        "unique_source_images":len({str(p) for p in images}),
        "shots":edits},indent=2,ensure_ascii=False))
    return stats["shots"]
