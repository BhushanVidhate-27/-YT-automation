"""Stage exactly one Dec 3 preview per matching channel. Never changes visibility."""
import json
import os
import re
import time
from pathlib import Path

def stage(root, lang, expected, yt, lookup, upload, sleep=time.sleep):
    if lang not in {"en", "hi"} or not re.fullmatch(r"UC[A-Za-z0-9_-]{22}", expected):
        raise ValueError("Missing or invalid configured language/channel")
    items = yt.channels().list(part="id", mine=True).execute().get("items", [])
    if [v.get("id") for v in items] != [expected]:
        raise RuntimeError("Authenticated account did not match the expected YouTube channel")
    movie = root / f"documentary_{lang}.mp4"
    caption = root / f"captions_{lang}.srt"
    if movie.stat().st_size < 1_000_000 or not caption.stat().st_size:
        raise RuntimeError("Preview artifact is incomplete")
    report = json.loads((root / "render_report.json").read_text(encoding="utf-8"))
    quality = json.loads((root / "quality_report.json").read_text(encoding="utf-8"))
    language = {"en": "english", "hi": "hindi"}[lang]
    if report.get("video_" + lang) != movie.name or not quality.get(language):
        raise RuntimeError("Preview report does not match the upload")
    topic = str(report.get("topic") or "").strip()
    if not topic:
        raise RuntimeError("Preview topic is missing")
    title = topic[:100] if lang == "en" else ("इतिहास: " + topic)[:100]
    marker = f"YT-AUTO-EPISODE:long-preview-47056052098:{lang}"
    description = ("Private documentary preview. AI-assisted artistic reconstructions."
                   if lang == "en" else "निजी डॉक्यूमेंट्री प्रीव्यू। एआई-सहायता से बनाए गए कलात्मक चित्र।")
    video_id = lookup(yt).get(marker)
    if not video_id:
        video_id = upload(yt, movie, title, description + "\n\n" + marker, privacy="private")
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise RuntimeError("Unexpected YouTube video ID")
    for attempt in range(40):
        details = yt.videos().list(part="snippet,status", id=video_id).execute().get("items", [])
        if not details:
            sleep(15)
            continue
        video = details[0]
        snip = video.get("snippet", {})
        status = video.get("status", {})
        if (video.get("id") != video_id or snip.get("channelId") != expected
                or marker not in snip.get("description", "").splitlines()
                or status.get("privacyStatus") != "private" or status.get("publishAt")):
            raise RuntimeError("Private YouTube receipt did not match the requested video; do not retry")
        if status.get("uploadStatus") == "processed":
            return video_id, "processed"
        if status.get("uploadStatus") in {"failed", "rejected", "deleted"}:
            raise RuntimeError("YouTube rejected the upload during processing; do not retry automatically")
        if attempt == 39:
            return video_id, "processing"
        sleep(15)
    raise RuntimeError("Could not verify private visibility; do not retry automatically")

if __name__ == "__main__":
    from youtube_uploader import youtube_client, existing_uploads, upload_private
    lang = os.environ["LANG_CODE"]
    vid, state = stage(Path("preview"), lang, os.environ["EXPECTED_YOUTUBE_CHANNEL_ID"],
                       youtube_client(), existing_uploads, upload_private)
    print(f"PRIVATE_YOUTUBE_RECEIPT {lang} {vid} {state}", flush=True)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
        f.write(f"Private {lang}: https://studio.youtube.com/video/{vid}/edit ({state})\n")
