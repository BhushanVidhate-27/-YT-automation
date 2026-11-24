"""Measured phrase timing, original procedural sound cues and rendered motion QA.

No external sound assets, no claim of phoneme or word alignment.
"""
import json
import math
import subprocess
from pathlib import Path
import captioning


def phrase_plan(scenes):
    groups=[captioning.chunks(scene,max_chars=58) for scene in scenes]
    if not groups or any(not g for g in groups):
        raise ValueError("Every scene needs a spoken phrase")
    return groups


def measured_captions(groups, durations, destination):
    flat=[part for group in groups for part in group]
    if len(flat)!=len(durations) or any(not math.isfinite(d) or d<=0 for d in durations):
        raise ValueError("Measured phrase durations do not match captions")
    elapsed=0.0
    lines=[]
    for i,(part,duration) in enumerate(zip(flat,durations),1):
        end=elapsed+duration
        lines.extend([str(i),captioning.timestamp(elapsed)+" --> "+captioning.timestamp(end),part,""])
        elapsed=end
    path=Path(destination)
    path.write_text("\n".join(lines).rstrip()+"\n",encoding="utf-8")
    scene_lengths=[]
    cursor=0
    for group in groups:
        scene_lengths.append(sum(durations[cursor:cursor+len(group)]))
        cursor+=len(group)
    return path,scene_lengths


def cue_events(shots):
    """One original cue per source scene, not one per repeated camera cut."""
    seen=set()
    events=[]
    for shot in shots:
        scene=shot.get("source_scene")
        if scene in seen:
            continue
        seen.add(scene)
        kind=shot.get("sfx_cue","none")
        if kind in ("step","impact","reveal","whoosh","ambience"):
            events.append((float(shot["start_seconds"])+0.18,kind))
    return events


def add_sound_cues(voice,shots,destination):
    """Mix quiet synthesized effects into narration without changing duration."""
    import numpy as np
    import soundfile as sf
    events=cue_events(shots)
    if not events:
        return voice,0
    raw=subprocess.run(["ffmpeg","-v","error","-i",str(voice),"-ac","1","-ar","24000",
                        "-f","f32le","-"],capture_output=True,check=True).stdout
    samples=np.frombuffer(raw,dtype="<f4").copy()
    rate=24000
    rng=np.random.default_rng(42)
    for start,kind in events:
        length={"step":.12,"impact":.24,"reveal":.32,"whoosh":.30,"ambience":.42}[kind]
        t=np.arange(round(rate*length))/rate
        env=np.sin(np.pi*t/length)**2
        if kind=="reveal":
            cue=np.sin(2*np.pi*(440*t+280*t*t))
        elif kind=="impact":
            cue=np.sin(2*np.pi*80*t)*np.exp(-12*t)+.18*rng.uniform(-1,1,len(t))
        elif kind=="step":
            cue=np.sin(2*np.pi*110*t)*np.exp(-20*t)
        else:
            cue=rng.uniform(-1,1,len(t))*.35
        i=max(0,round(start*rate))
        n=min(len(t),max(0,len(samples)-i))
        samples[i:i+n]+=(.045*env*cue)[:n]
    sf.write(destination,np.clip(samples,-.98,.98),rate)
    return Path(destination),len(events)


def rendered_motion(path):
    """Sample decoded frames, not planned metadata; measure frame variation.

    Camera movement also contributes, so this cannot certify independent
    background motion or visual storytelling.
    """
    result=subprocess.run(["ffmpeg","-v","error","-i",str(path),"-vf",
        "fps=2,scale=96:54,format=gray","-f","rawvideo","-"],
        capture_output=True,check=True,timeout=180)
    import numpy as np
    pixels=np.frombuffer(result.stdout,dtype=np.uint8)
    if len(pixels)<2*96*54 or len(pixels)%(96*54):
        return {"samples":0,"mean_change":0.0,"changed_fraction":0.0}
    frames=pixels.reshape(-1,96*54).astype(np.int16)
    deltas=np.abs(np.diff(frames,axis=0)).mean(axis=1)
    black=(frames.max(axis=1)<20)
    longest=0
    current=0
    for value in deltas:
        current=current+1 if value<.08 else 0
        longest=max(longest,current)
    return {"samples":len(frames),"mean_change":round(float(deltas.mean()),3),
            "changed_fraction":round(float((deltas>.35).mean()),3),
            "black_frame_fraction":round(float(black.mean()),3),
            "longest_near_freeze_seconds":longest/2,
            "suspected_internal_cuts":int((deltas>25).sum())}
