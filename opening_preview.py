"""Render a bounded editorial opening using only its visible scene images."""
import json
import math
import subprocess
import zipfile
from pathlib import Path
import production_standards as standards

def opening_lengths(durations, seconds=30, max_images=3):
    if not math.isfinite(seconds) or seconds<=0:
        raise ValueError("Opening duration must be positive")
    selected=[]
    remaining=seconds
    for raw in durations:
        length=float(raw)
        if not math.isfinite(length) or length<=0:
            raise ValueError("Invalid narration timing")
        take=min(length,remaining)
        selected.append(take)
        remaining-=take
        if remaining<.0001:
            break
    if remaining>.0001 or len(selected)>max_images:
        raise ValueError("Opening must cover 30 seconds with no more than 3 images")
    return selected

def render_opening(out, voice, lengths, scenes, plan, edits, config, topic, generate_images, render):
    from visual_framing import make_scene_review
    from hyperframes_renderer import build_project
    out=Path(out)
    timing=opening_lengths(lengths)
    n=len(timing)
    visuals,generated,credits,placeholders=generate_images(plan[:n],topic)
    if len(visuals)!=n or placeholders or len(generated)+len(credits)<n:
        raise RuntimeError("Opening requires a genuine illustration or attributed image for each scene")
    for p in visuals:
        standards.validate_source_image(p)
    preview_voice=out/"opening_narration.wav"
    subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",str(voice),
                    "-t","30","-c:a","pcm_s16le",str(preview_voice)],check=True,timeout=90)
    final=render(visuals,timing,preview_voice,"opening",edits[:n])
    report=standards.validate_video(final,30,config)
    if abs(report["seconds"]-30)>.2:
        raise RuntimeError("Opening is not within 0.2 seconds of the 30-second target")
    project=build_project(visuals,timing,edits[:n],out/"opening_hyperframes",topic)
    with zipfile.ZipFile(out/"opening-hyperframes.zip","w",zipfile.ZIP_DEFLATED) as archive:
        for file in sorted(project.rglob("*")):
            if file.is_file():
                archive.write(file,file.relative_to(project))
        archive.write(preview_voice,"opening_narration.wav")
    metadata=make_scene_review(visuals,plan[:n],out,(config["width"],config["height"]))
    (out/"opening_report.json").write_text(json.dumps({"status":"PREVIEW_ONLY","topic":topic,
        "seconds":report["seconds"],"scenes":n,"max_scene_images":3,"attribution":credits,
        "review":metadata,"renderer":"ffmpeg","editable_composition":"opening-hyperframes.zip"},
        ensure_ascii=False,indent=2),encoding="utf-8")
    print("OPENING_PREVIEW_READY",final,flush=True)
