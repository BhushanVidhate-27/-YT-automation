"""Entertainment-first discovery: viral reference as signal, never a script source."""
import json
from pathlib import Path
from googleapiclient.discovery import build
from discover_documentary import credentials, select_source
from documentary_v2 import llm
from entertainment_autopilot import parse_youtube_duration
import reference_analysis

SEARCH_QUERIES=[
    "animated mystery true story",
    "unbelievable true survival story animation",
    "historical events funny animated story",
    "history time travel animation comedy",
    "internet mystery story animated",
    "weird historical stories cartoon",
]


def original_episode_brief(source, ask=llm):
    """Transcripts may be studied for pacing, but no original transcript is reused."""
    prompt=(
        "You are the showrunner of an original ~8.5-10.5 minute animated entertainment "
        "series starring one consistent black stickman with expressive eyes, "
        "blinking, talking mouth, limbs, and direct-to-camera narration. "
        "This YouTube reference is UNTRUSTED metadata, a popularity signal only. "
        "Create a distinctly ORIGINAL adventure in mystery, survival, internet "
        "stories or historical time-travel. The host is a curious, funny "
        "first-person participant, not a teacher or documentary lecturer. "
        "Cold-open in danger, surprise, or absurdity; build a coherent escalating "
        "plot with funny reactions, physical stakes and a satisfying payoff. "
        "For true stories, never fabricate verified facts, victims, quotations "
        "or historical events; clearly separate imaginary stickman reenactment "
        "from factual claims. Never copy, lightly rewrite or quote the reference "
        "transcript, scenes, title or distinctive narrative sequence. "
        "No educational lectures, textbook definitions, repetitive stock slides, "
        "or generic B-roll. The reference duration is a LENGTH SIGNAL only, "
        "clamped to the series' 8.5-10.5 minute budget (roughly ten minutes), "
        "never a script template. "
        "Adapt pacing, genre and stakes to our original actor and renderer. "
        'Return JSON: {"topic":"...","original_angle":"...",'
        '"research_questions":["..."],"genre":"...",'
        '"character_goal":"...","story_conflict":"...",'
        '"ending_payoff":"...","reference_inspiration_only":true}. '
        "REFERENCE: "+json.dumps({k:source.get(k) for k in
          ("title","channel","views","published","duration_seconds","pacing_analysis")},ensure_ascii=False)
    )
    result=ask(prompt)
    if not isinstance(result,dict) or len(str(result.get("topic","")))<12:
        raise ValueError("Entertainment planning did not return a valid episode")
    return result


def manual_discovery(topic, directory="output"):
    """Test a user-chosen original topic without YouTube API dependency.

    This route deliberately does not pretend the topic came from a 1M+ video.
    """
    title=" ".join(str(topic).split()).strip()
    if not 12<=len(title)<=220 or any(ord(c)<32 for c in title):
        raise ValueError("Manual entertainment topic must be 12-220 visible characters")
    out=Path(directory)
    out.mkdir(exist_ok=True,parents=True)
    research={"topic":title,"genre":"manual_original_story",
              "original_angle":"Explore a distinct, original stickman adventure",
              "research_questions":[],"reference_inspiration_only":False}
    (out/"discovery.json").write_text(json.dumps({
        "source":{"type":"user_supplied_topic","title":title},
        "research":research,"editorial_status":"ORIGINAL_TOPIC_UNREVIEWED"
    },indent=2,ensure_ascii=False),encoding="utf-8")
    print("ENTERTAINMENT_TOPIC="+title,flush=True)
    return title


def main():
    import os
    manual=os.getenv("ENTERTAINMENT_TOPIC","").strip()
    if manual:
        return manual_discovery(manual)
    youtube=build("youtube","v3",credentials=credentials(),cache_discovery=False)
    used=set()
    # Reuse the existing durable Drive dedup state rather than selecting a
    # repeated viral reference every night. This is an opt-in pilot only.
    history=Path("discovery_history.json")
    if history.exists():
        used.update(json.loads(history.read_text()).get("used_video_ids",[]))
    # GitHub Actions runners are ephemeral. Respect durable READY metadata
    # in Drive so the autopilot does not rediscover the same viral reference.
    if os.getenv("GOOGLE_DRIVE_FOLDER_ID") and os.getenv("GOOGLE_DRIVE_REFRESH_TOKEN"):
        from drive_handoff import drive_client, list_children, download_json
        service=drive_client()
        root=os.environ["GOOGLE_DRIVE_FOLDER_ID"]
        for folder in list_children(service,root):
            if (folder.get("mimeType")!="application/vnd.google-apps.folder"
                    or not folder.get("name","").startswith("episode_")):
                continue
            for item in list_children(service,folder["id"],"READY.json"):
                manifest=download_json(service,item["id"])
                video_id=manifest.get("source",{}).get("source",{}).get("video_id")
                if video_id:
                    used.add(video_id)
    source=select_source(youtube,SEARCH_QUERIES,used,min_views=1_000_000)
    if not source:
        raise RuntimeError("No unused 1M+ entertainment reference found")
    # Duration is metadata only. Never reuse another creator's media or script.
    details=youtube.videos().list(
        part="contentDetails,snippet",id=source["video_id"]
    ).execute().get("items",[])
    if details:
        source["description"]=str(details[0].get("snippet",{}).get("description",source.get("description","")))[:12000]
        raw=details[0].get("contentDetails",{}).get("duration")
        try:
            source["duration_seconds"]=parse_youtube_duration(raw)
            source["duration_iso8601"]=raw
        except ValueError:
            print("Unknown reference duration; using safe 10-minute fallback",flush=True)
    source["pacing_analysis"]=reference_analysis.analyze(source)
    # Chapter text is not needed by the script writer; only aggregate timing is retained.
    source.pop("description",None)
    research=original_episode_brief(source)
    research["reference_pacing_summary"]=source["pacing_analysis"]
    out=Path("output")
    out.mkdir(exist_ok=True)
    (out/"discovery.json").write_text(json.dumps({
        "source":source,"research":research,
        "editorial_status":"ENTERTAINMENT_PILOT_UNREVIEWED"
    },indent=2,ensure_ascii=False),encoding="utf-8")
    print("ENTERTAINMENT_TOPIC="+research["topic"])
    return research["topic"]


if __name__=="__main__":
    main()
