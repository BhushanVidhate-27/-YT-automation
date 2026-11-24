"""Fail-closed quality gate for entertainment video delivery.

No slide show means more than a moving host over static background.
This gate deliberately blocks the current stickman pilot until moving
backgrounds, scene interactions, and audio-driven mouth animation exist.
"""
import json
from pathlib import Path


def assess(render_report, scene_report, *, strict=True):
    """Evaluate actual evidence rather than assuming animation from a label."""
    evidence={
        "animated_character":bool(scene_report.get("character_rig_animated",False)),
        "speech_synchronized_mouth":bool(scene_report.get("phoneme_aligned_mouth",False)),
        "animated_environment":bool(scene_report.get("environment_animation_verified",False)),
        "character_scene_interaction":bool(scene_report.get("scene_interactions_verified",False)),
        "no_static_slideshow":bool(scene_report.get("all_scenes_have_independent_motion",False)),
    }
    durations=[float(render_report.get("english_audio_seconds",0)),
               float(render_report.get("hindi_audio_seconds",0))]
    # English/Hindi TTS duration may differ, allow both around 10 min.
    duration_ok=all(510<=t<=690 for t in durations)
    return {"passed":duration_ok and all(evidence.values()),
            "target_seconds":600,"duration_ok":duration_ok,
            "duration_seconds":durations,
            "evidence":evidence,
            "missing":[k for k,v in evidence.items() if not v],
            "policy":"No slideshow, actual character/environment motion and speech-synced mouth"}


def verify(output="output",strict=True):
    folder=Path(output)
    report=json.loads((folder/"render_report.json").read_text(encoding="utf-8"))
    evidence_path=folder/"animation_evidence.json"
    evidence=json.loads(evidence_path.read_text(encoding="utf-8")) if evidence_path.exists() else {}
    result=assess(report,evidence,strict=strict)
    (folder/"entertainment_quality_gate.json").write_text(
        json.dumps(result,indent=2),encoding="utf-8")
    if strict and not result["passed"]:
        raise RuntimeError("Entertainment episode BLOCKED before Drive READY: "+
                           ", ".join(result["missing"])+
                           ("; video duration outside 8.5–11.5 minutes" if not result["duration_ok"] else ""))
    if not strict:
        # Trial mode still requires complete, nonempty, technically valid
        # videos and metadata; documentary_v2 and drive_handoff enforce those.
        # Report artistic limitations but do not block private experiments.
        result["trial_accepted"]=True
        result["quality_approved"]=False
        (folder/"entertainment_quality_gate.json").write_text(
            json.dumps(result,indent=2),encoding="utf-8")
    return result


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--trial",action="store_true",
                        help="Report animation issues but allow private trial handoff")
    args=parser.parse_args()
    verify(strict=not args.trial)
