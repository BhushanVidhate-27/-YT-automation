"""One-click reference-aware entertainment trial settings.

Creative choices are based on *metadata*, not imitation of a reference
video. Technical choices are bounded to protect the free-first CPU runner.
"""
import json
import math
import os
import re
from pathlib import Path
from entertainment_direction import choose_style

MIN_SECONDS=510
MAX_SECONDS=630
FALLBACK_SECONDS=600


def parse_youtube_duration(iso):
    """Parse YouTube contentDetails.duration, including day/hour components."""
    match=re.fullmatch(
        r"P(?:(?P<days>\d+)D)?(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?)?",
        str(iso or ""))
    if not match or not any(v is not None for v in match.groupdict().values()):
        raise ValueError("Invalid YouTube video duration")
    values={k:int(v or 0) for k,v in match.groupdict().items()}
    seconds=(values["days"]*86400+values["hours"]*3600+
             values["minutes"]*60+values["seconds"])
    if seconds<=0:
        raise ValueError("YouTube video duration cannot be zero")
    return seconds


def plan(source,research):
    """Choose a safe duration, storyboard size and visual style automatically."""
    raw=source.get("duration_seconds")
    try:
        reference_seconds=int(raw)
        if reference_seconds<=0 or reference_seconds>86400:
            raise ValueError("Unusable reference length")
        source_known=True
    except (ValueError,TypeError):
        reference_seconds=FALLBACK_SECONDS
        source_known=False

    # Preserve our original ~10-minute series intent; a 2-hour reference
    # cannot silently trigger two hours of CPU/GPU work or quota spending.
    target=max(MIN_SECONDS,min(MAX_SECONDS,reference_seconds))
    genre=str(research.get("genre",""))[:100]
    topic=str(research.get("topic",""))[:220]
    style=choose_style("auto",genre,topic)
    words=int(round(target/60*150/5))
    words=max(250,min(315,words))
    scenes=max(30,min(42,int(round(36*target/600))))
    analysis=source.get("pacing_analysis") or {}
    shots_per_minute=12
    if analysis.get("visual_analysis_available"):
        try:
            measured=float(analysis["estimated_cuts_per_minute"])
            if math.isfinite(measured):
                shots_per_minute=max(10,min(16,round(measured)))
        except (TypeError,ValueError,KeyError):
            pass
    return {
        "autopilot_version":2,
        "source":"youtube_reference" if source_known else "fallback_no_reference_length",
        "reference_video_id":source.get("video_id"),
        "reference_duration_seconds":reference_seconds if source_known else None,
        "target_duration_seconds":target,
        "length_policy":"Follow reference length when 8.5–10.5 min; cap outside range to keep CPU trial affordable",
        "target_words_per_act":words,
        "target_scenes":scenes,
        "target_shots_per_minute":shots_per_minute,
        "reference_pacing_analysis":analysis,
        "entertainment_visual_style":style,
        "video_renderer":"ffmpeg",
        "video_quality":"draft-720p",
        "video_width":1280,"video_height":720,
        "burn_subtitles":True,
        "kaggle_motion":False,
        "trial_upload":True,
        "youtube_visibility":"private",
        "story_genre":genre,
    }


def build_from_discovery(discovery_file="output/discovery.json",out_dir="output"):
    discovery=json.loads(Path(discovery_file).read_text(encoding="utf-8"))
    source=discovery.get("source",{})
    research=discovery.get("research",{})
    if not isinstance(source,dict) or not isinstance(research,dict):
        raise ValueError("Discovery metadata must be objects")
    result=plan(source,research)
    folder=Path(out_dir)
    folder.mkdir(parents=True,exist_ok=True)
    (folder/"entertainment_autopilot.json").write_text(
        json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
    return result


def github_env(result):
    """GitHub Actions environment file: only validated/locally-generated data."""
    variables={
        "TARGET_SCENES":str(result["target_scenes"]),
        "TARGET_WORDS_PER_ACT":str(result["target_words_per_act"]),
        "TARGET_DURATION_SECONDS":str(result["target_duration_seconds"]),
        "TARGET_SHOTS_PER_MINUTE":str(result.get("target_shots_per_minute",12)),
        "ENTERTAINMENT_VISUAL_STYLE":result["entertainment_visual_style"],
        "VIDEO_RENDERER":"ffmpeg",
        "VIDEO_WIDTH":"1280","VIDEO_HEIGHT":"720",
        "BURN_SUBTITLES":"true","ENABLE_KAGGLE_MOTION":"false",
    }
    if not 250<=int(variables["TARGET_WORDS_PER_ACT"])<=315:
        raise ValueError("Invalid narration length")
    return "".join(f"{key}={value}\n" for key,value in variables.items())


def main():
    result=build_from_discovery()
    target=os.getenv("GITHUB_ENV")
    if target:
        with open(target,"a",encoding="utf-8") as stream:
            stream.write(github_env(result))
    summary=os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary,"a",encoding="utf-8") as stream:
            stream.write("### Automatically chosen entertainment trial settings\n\n")
            stream.write(f"- Reference duration: {result['reference_duration_seconds'] or 'unknown'} seconds\n")
            stream.write(f"- Target duration: {result['target_duration_seconds']} seconds (bounded CPU trial)\n")
            stream.write(f"- Story style: {result['entertainment_visual_style']}\n")
            stream.write(f"- Scene count: {result['target_scenes']}\n")
            stream.write("- Caption mode: burned-in + SRT sidecars\n")
            stream.write("- Delivery: Google Drive READY then YouTube PRIVATE after success\n")
    print(json.dumps(result,indent=2,ensure_ascii=False))


if __name__=="__main__":
    main()
