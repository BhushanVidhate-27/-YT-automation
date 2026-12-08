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

CAMERAS=tuple(name for name in standards.CAMERAS if name!="detail")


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



def long_timeline(images,durations,edits):
    """Frame-exact pacing from recorded narration without changing source budgets.

    Prefer a new storyboard asset at each source boundary. Only split longer
    source beats when the edit requires it, labeling any reframing as reused art.
    """
    cfg=standards.policy()
    fps=cfg["fps"]
    if not images or not len(images)==len(durations)==len(edits):
        raise ValueError("Images, durations and edits must align")
    explainer=os.getenv("EXPLAINER_MODE","false").lower()=="true"
    body_max=min(cfg["max_shot_seconds"],standards.LONG_BODY_MAX_SECONDS)
    if not explainer:
        body_max=min(body_max,60.0/cfg["min_shots_per_minute"])
    lengths=[];pictures=[];shots=[]
    elapsed=0.0; frame=0
    for scene,(image,seconds,edit) in enumerate(zip(images,durations,edits)):
        seconds=float(seconds)
        if not math.isfinite(seconds) or seconds<=0:
            raise ValueError("Scene duration must be positive and finite")
        elapsed+=seconds
        end=round(elapsed*fps)
        if end<=frame:
            raise ValueError("A spoken scene is shorter than one frame")
        opening=frame<standards.LONG_OPENING_SECONDS*fps
        cap=math.floor(min(body_max,standards.LONG_OPENING_MAX_SECONDS if opening else body_max)*fps)
        initial_cap=math.floor(min(body_max,standards.LONG_HOOK_MAX_SECONDS)*fps)
        count=end-frame
        first=0
        if not shots and count>initial_cap:
            # Do not tack on a blink cut if the hook is only slightly too long.
            first=min(initial_cap, count//2 if count<=initial_cap+2*fps else initial_cap)
        remainder=count-first
        ideal=(min(cap/fps,3.5) if opening and not explainer else
               cap/fps if explainer else min(cap/fps,60/cfg["target_shots_per_minute"]))
        floor=min(cfg["min_shot_seconds"],ideal)
        portions=_cut_count(remainder/fps,ideal,cap/fps,floor)
        # Partition using differences between cumulative frame counts, not
        # individually rounded durations (would drift across long episodes).
        bounds=([first] if first else [])+[first+(i*remainder)//portions for i in range(1,portions+1)]
        start=frame
        for beat,offset in enumerate(bounds):
            stop=frame+offset
            length=(stop-start)/fps
            camera=("detail" if beat%2 else
                    "hold" if explainer else edit.get("camera","push_in"))
            if camera not in CAMERAS and camera!="detail":
                camera="push_in"
            if beat and camera==shots[-1]["camera"]:
                camera="hold" if camera=="detail" else "detail"
            shot={**edit,"camera":camera,"source_scene":scene,
                  "source_asset":str(image),"beat":beat,
                  "start_seconds":start/fps,"end_seconds":stop/fps,
                  "duration_seconds":length,"transition":"cut",
                  "long_form_pacing":True}
            if beat:
                shot.update(overlay_type="none",overlay_text="")
            shots.append(shot);pictures.append(image);lengths.append(length)
            start=stop
        frame=end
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
