"""Select a source video to research without copying its wording.

Requires YouTube Data API OAuth credentials; transcript retrieval is best-effort.
Unavailable captions do not cause us to invent or scrape a transcript.
"""
import json
import os
import re
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from documentary_v2 import llm

YOUTUBE_SCOPE = "https://www.googleapis.com/auth/youtube.readonly"


def credentials():
    return Credentials(
        token=None, refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        scopes=[YOUTUBE_SCOPE],
    )


def select_source(youtube, queries, used_ids):
    """Search educational history, avoid repeats; source only research input."""
    candidates = []
    for q in queries:
        response = youtube.search().list(
            part="snippet", q=q, type="video", maxResults=12,
            videoDuration="medium", safeSearch="strict",
        ).execute()
        for row in response.get("items", []):
            video_id = row.get("id", {}).get("videoId", "")
            snippet = row.get("snippet", {})
            if not re.fullmatch(r"[\w-]{11}", video_id) or video_id in used_ids:
                continue
            title = snippet.get("title", "").strip()
            if not title:
                continue
            candidates.append({
                "video_id": video_id, "title": title,
                "description": snippet.get("description", "")[:2000],
                "channel": snippet.get("channelTitle", ""),
                "published": snippet.get("publishedAt", ""),
                "url": "https://www.youtube.com/watch?v=" + video_id,
            })
    # Deterministic selection with stable seen-video history.
    return candidates[0] if candidates else None


def get_caption_best_effort(video_id, max_chars=18000):
    """Use publicly offered subtitles with yt-dlp; no audio downloading."""
    import tempfile
    import subprocess
    from pathlib import Path
    with tempfile.TemporaryDirectory() as directory:
        try:
            subprocess.run([
                "yt-dlp", "--skip-download", "--write-auto-subs", "--write-subs",
                "--sub-langs", "en.*", "--sub-format", "vtt",
                "--no-playlist", "--output", str(Path(directory) / "source.%(ext)s"),
                "https://www.youtube.com/watch?v=" + video_id
            ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=90, check=True)
        except (FileNotFoundError, subprocess.SubprocessError):
            return None
        files = sorted(Path(directory).glob("*.vtt"))
        if not files:
            return None
        text = files[0].read_text(encoding="utf-8", errors="ignore")
        lines = []
        previous = ""
        for line in text.splitlines():
            line = line.strip()
            if not line or "-->" in line or line.startswith(("WEBVTT","Kind:","Language:","NOTE")):
                continue
            if re.fullmatch(r"\d+", line):
                continue
            cleaned = re.sub(r"<[^>]+>", "", line)
            cleaned = re.sub(r"\{[^}]+\}", "", cleaned).strip()
            if cleaned and cleaned != previous:
                lines.append(cleaned)
                previous = cleaned
        return " ".join(lines)[:max_chars] or None


def plan_original_topic(source, transcript, ask=llm):
    """Derive a distinct research angle, rather than paraphrasing a whole transcript."""
    excerpt = (transcript or "")[:14000]
    prompt = (
        "You are a historical research producer. A YouTube video was discovered, "
        "but its narration is copyrighted. DO NOT translate, reproduce, closely paraphrase, "
        "or mirror its narrative progression. Select an independent, specific research topic "
        "inspired only by general historical subject matter. Never claim the source's "
        "historical statements are fact-checked. Suggest 4 independently verifiable "
        "research questions and distinct narrative outline. "
        "If captions are missing, base the topic on title/description only. "
        'Return JSON: {"topic":"...","research_questions":["..."],"original_angle":"...",'
        '"source_excerpt_used":false}. Video metadata: '
        + json.dumps(source, ensure_ascii=False)
        + ". Captions as background context only: " + excerpt
    )
    data = ask(prompt)
    if not isinstance(data, dict) or len(str(data.get("topic", "")).strip()) < 12:
        raise ValueError("Invalid independent research angle")
    return data


def main():
    output = Path("output")
    output.mkdir(exist_ok=True)
    history = Path(os.environ.get("DISCOVERY_HISTORY", "discovery_history.json"))
    previous = json.loads(history.read_text()) if history.exists() else {"used_video_ids":[]}
    used = set(previous.get("used_video_ids", []))
    # Persist discovery history in already completed Drive manifests across fresh CI runners.
    # Avoid treating temporary GitHub Actions files as durable state.
    if os.getenv("GOOGLE_DRIVE_FOLDER_ID") and os.getenv("GOOGLE_DRIVE_REFRESH_TOKEN"):
        from drive_handoff import drive_client, list_children, download_json
        service = drive_client()
        for folder in list_children(service,os.environ["GOOGLE_DRIVE_FOLDER_ID"]):
            if folder.get("mimeType") != "application/vnd.google-apps.folder":
                continue
            if not folder.get("name","").startswith("episode_"):
                continue
            for item in list_children(service,folder["id"],"READY.json"):
                manifest = download_json(service,item["id"])
                source = manifest.get("source",{}).get("source",{})
                video_id = source.get("video_id")
                if video_id: used.add(video_id)
    youtube = build("youtube", "v3", credentials=credentials(), cache_discovery=False)
    phrases = [
        "history documentary ancient engineering", "medieval trade history explained",
        "history documentary ancient civilizations", "historical inventions documentary"
    ]
    source = select_source(youtube, phrases, used)
    if source is None:
        raise RuntimeError("No unused history videos found; refusing to duplicate")
    captions = get_caption_best_effort(source["video_id"])
    research = plan_original_topic(source, captions)
    result = {"source":source,"research":research,"captions_found":bool(captions),
              "captions_usage":"background only; not reused in narration",
              "editorial_status":"UNVERIFIED"}
    (output/"discovery.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
    # Save history only after the production + Drive handoff commits successfully.
    (output/"proposed_discovery_history.json").write_text(
        json.dumps({"used_video_ids":list(used | {source["video_id"]})},indent=2))
    print("DOCUMENTARY_TOPIC=" + research["topic"])
    return research["topic"]


if __name__=="__main__":
    main()
