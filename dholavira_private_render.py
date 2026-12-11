"""Render corrected Dholavira EN/HI videos privately from reviewed inputs."""
import hashlib
import json
import os
from pathlib import Path

import audio_engine
import captioning
import compact_explainer
import documentary_v2 as renderer
import dholavira_editorial_art as art
import production_standards as standards
import youtube_packaging


def main():
    out=renderer.OUT
    if (os.getenv("PUBLISH")!="false" or os.getenv("VIDEO_RENDERER")!="ffmpeg"
            or os.getenv("REQUIRE_VISUAL_SOURCE_GATE")!="true"):
        raise ValueError("Corrected full review must stay private with source checks")
    voice=json.loads((out/"dholavira_narration_preflight.json").read_text(encoding="utf-8"))
    if voice.get("evidence_key")!=art.FROZEN_KEY or voice.get("title")!=art.TITLE:
        raise ValueError("Narration preflight does not match pinned topic")
    tracks={}
    for lang, filename in (("en","narration.wav"),("hi","narration_hi.mp3")):
        track=voice["tracks"][lang]
        lengths=track["scene_seconds"]
        audio=out/filename
        if len(lengths)!=9 or any(s<=0 for s in lengths):
            raise ValueError("Invalid narration scene boundaries")
        compact_explainer.check_runtime(sum(lengths))
        if hashlib.sha256(audio.read_bytes()).hexdigest()!=track["narration_sha256"]:
            raise ValueError("Reviewed narration audio changed")
        captions=out/f"captions_{lang}.srt"
        subtitle_metrics=captioning.validate_srt(captions,sum(lengths))
        tracks[lang]=(audio,lengths,captions,subtitle_metrics)
    images,credits=art.create(out)
    mix=standards.visual_source_quality(len(images),0,0,0,original_editorial=len(credits))
    if not mix["passes_source_mix_gate"] or mix["original_editorial_schematics"]!=9:
        raise RuntimeError("Visual source mix is not the expected editorial artwork")
    (out/"media_credits.json").write_text(json.dumps(credits,indent=2),encoding="utf-8")
    (out/"visual_source_report.json").write_text(json.dumps(mix,indent=2),encoding="utf-8")
    staged=json.loads((out/"compact_storyboard.json").read_text(encoding="utf-8"))
    scenes=[s for act in staged["result"]["acts"] for s in act["scenes"]]
    edits=[{"camera":"hold","overlay_type":"none","overlay_text":"",
            "preserve_diagram_frame":True,"subject":"Explanatory diagram",
            "single_action":s["visual"]} for s in scenes]
    youtube_packaging.create_pack(art.TITLE,images,tracks["en"][1],tracks["hi"][1],
                                 out,credits=credits,opening={"en":scenes[0]["narration"],
                                 "hi":json.loads(Path("ops/dec11-dholavira-hindi.json").read_text(encoding="utf-8"))[0]})
    quality={}
    for lang,(audio,lengths,captions,subtitle_metrics) in tracks.items():
        video=renderer.render_language(images,lengths,audio,lang,edits.copy())
        mastered=audio_engine.master(video)
        if os.getenv("BURN_SUBTITLES","false")=="true":
            captioning.burn_into_video(video,captions)
        quality[lang]={"technical":standards.validate_video(video,sum(lengths),standards.policy(),require_mastered=True),
                       "captions":subtitle_metrics,"master":mastered}
    report={"title":art.TITLE,"visual_source":mix,"tracks":quality,
            "editorial_status":"PENDING_FINAL_REVIEW","publishing_enabled":False}
    (out/"dholavira_full_review.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")


if __name__=="__main__":
    main()
