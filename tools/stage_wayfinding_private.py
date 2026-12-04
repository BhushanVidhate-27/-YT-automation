"""Upload the verified wayfinding pair privately to the configured English channel."""
import json
import os
from pathlib import Path
import re
import time
from youtube_uploader import youtube_client, existing_uploads, upload_private

def stage(root=Path(".")):
    long_dir=root/"output"
    short_dir=root/"short_preview"
    topic="How Polynesian Wayfinders Found Land Before They Could See It"
    project=json.loads((long_dir/"script.json").read_text(encoding="utf-8"))
    long_report=json.loads((long_dir/"render_report.json").read_text(encoding="utf-8"))
    quality=json.loads((long_dir/"quality_report.json").read_text(encoding="utf-8"))
    short_report=json.loads((short_dir/"short_report.json").read_text(encoding="utf-8"))
    if (project["title"]!=topic or project.get("editorial_status")!="REVISED_PREVIEW"
            or long_report["topic"]!=topic or long_report.get("video_en")!="documentary_en.mp4"
            or long_report.get("video_hi") or not quality.get("english")
            or short_report["topic"]!=topic or not short_report["captions_burned_in"]
            or not 35<=short_report["duration"]<=55 or short_report["publish"] is not False):
        raise RuntimeError("The expected reviewed English preview pair did not pass validation")
    sources=project["source_urls"]
    if len(sources)!=2 or not all(s.startswith("https://") for s in sources):
        raise RuntimeError("Source references are missing")
    pair={"long":(long_dir/"documentary_en.mp4",topic),
          "short":(short_dir/"wayfinding_short_en.mp4",short_report["title"])}
    if any(not movie.is_file() or movie.stat().st_size<1_000_000 for movie,_ in pair.values()):
        raise RuntimeError("The exact verified MP4 pair is incomplete")
    expected=os.environ.get("EXPECTED_YOUTUBE_CHANNEL_ID","")
    yt=youtube_client()
    if not re.fullmatch(r"UC[A-Za-z0-9_-]{22}",expected):
        raise RuntimeError("Missing configured English channel")
    channels=yt.channels().list(mine=True,part="id").execute().get("items",[])
    if [x["id"] for x in channels]!=[expected]:
        raise RuntimeError("YouTube credentials do not match the English channel")
    known=existing_uploads(yt)
    for kind,(movie,title) in pair.items():
        marker=f"YT-AUTO-EPISODE:wayfinding-dec04-2026-{kind}:en"
        desc=("How Pacific wayfinders used the ocean and sky to navigate. Original narration and "
              "AI-assisted artistic illustrations; not archival footage.\n\nSources:\n"
              +"\n".join(sources)+"\n\n"+marker)
        vid=known.get(marker) or upload_private(yt,movie,title,desc,privacy="private")
        if not re.fullmatch(r"[A-Za-z0-9_-]{11}",vid):
            raise RuntimeError("Invalid video ID; do not automatically retry")
        verified=False
        for attempt in range(40):
            details=yt.videos().list(part="snippet,status",id=vid).execute().get("items",[])
            if len(details)==1:
                item=details[0]
                snippet,status=item["snippet"],item["status"]
                if (item["id"]!=vid or snippet["channelId"]!=expected
                        or marker not in snippet["description"].splitlines()
                        or status["privacyStatus"]!="private" or status.get("publishAt")):
                    raise RuntimeError("Unsafe or mismatched receipt; do not retry")
                state=status.get("uploadStatus")
                if state in {"failed","rejected","deleted"}:
                    raise RuntimeError("YouTube rejected processing; do not retry")
                if not verified:
                    print(f"WAYFINDING_PRIVATE_RECEIPT {kind} {vid} verified",flush=True)
                    verified=True
                if state=="processed":
                    print(f"WAYFINDING_PRIVATE_RECEIPT {kind} {vid} processed",flush=True)
                    break
                if attempt==39:
                    print(f"WAYFINDING_PRIVATE_RECEIPT {kind} {vid} processing",flush=True)
            if attempt<39:
                time.sleep(15)
        if not verified:
            raise RuntimeError("No verified private receipt. Do not attempt a second upload.")

if __name__=="__main__":
    stage()
