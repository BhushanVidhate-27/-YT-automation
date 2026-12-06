"""Artifact-only recut from reviewed bilingual narration and explicit shot directions."""
import collections
import json
import os
import re
import sys
from pathlib import Path

import documentary_v2 as d
import documentary_enhancements as enh
import performance_media as pm
import documentary_standards as standards
import speech_timing
from explainer_editorial import edit_decisions

def validate(brief):
    beats=brief["beats"]
    if not 10<=len(beats)<=18 or not brief["sources"]:
        raise ValueError("Expected 10–18 sourced beats")
    for k in ("en","hi","visual"):
        if any(not isinstance(b.get(k),str) or not b[k].strip() for b in beats):
            raise ValueError(f"Missing {k} beat")
    if any(not re.search(r"[\u0900-\u097f]",b["hi"]) for b in beats):
        raise ValueError("Missing Hindi text")
    if len({b["visual"] for b in beats})!=len(beats):
        raise ValueError("Visual directions must be unique")
    return beats

def main(brief):
    assert os.getenv("PUBLISH","false")=="false"
    beats=validate(brief)
    images=[]
    for i,b in enumerate(beats):
        art=("Original 2D cel-shaded history documentary, modern clean stickman animation aesthetic, "
             "for 16:9 video; important subject and essential props in center 64% for crop. "
             "Period setting, bold clear silhouettes, no modern objects, NO text, NO readable marks. "+b["visual"])
        image=d.image(art,i,brief["title_en"],b["en"])
        standards.validate_source_image(image)
        images.append(image)
        print("RECUT_APPROVAL_ART_CANDIDATE",i+1,flush=True)
    work=d.WORK
    out=d.OUT
    d.visual_framing.make_scene_review(images,[{'narration':b['en'],'subject':b['visual']} for b in beats],out,(1920,1080))
    for lang in ("en","hi"):
        scenes=[b[lang] for b in beats]
        groups=pm.phrase_plan(scenes)
        flat=[part.replace("\n"," ") for group in groups for part in group]
        if lang=="en":
            voice, lengths=d.audio(flat)
        else:
            voice, lengths=enh.hindi_audio_with_durations(flat,work,out)
        captions,durations=pm.measured_captions(groups,lengths,out/f"captions_{lang}.srt")
        d.captioning.validate_srt(captions,sum(durations))
        edits=[{**edit,"camera":("push_in","pull_out","pan_right","push_in")[i%4],
                "subject":beats[i]["visual"],"single_action":beats[i]["visual"],
                "overlay_type":"none","style_id":"cinematic-stickman-2d"} for i,edit in enumerate(edit_decisions(scenes))]
        video=d.render_language(images,durations,voice,lang,edits)
        print("RECUT_ARTIFACT_READY",lang,round(sum(durations),2),Path(video).name,flush=True)
    (out/"editorial-brief.json").write_text(json.dumps(brief,ensure_ascii=False,indent=2),encoding="utf-8")
    (out/"REVIEW_REQUIRED.txt").write_text("Draft artifacts only. Verify historical visuals, both narrations, caption timings, and upload metadata before public release.\n",encoding="utf-8")

if __name__=="__main__":
    brief=json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    validate(brief)
    if "--validate-only" not in sys.argv:
        main(brief)
