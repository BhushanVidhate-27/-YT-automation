"""Explicit migration-only private upload; never publishes or creates a READY manifest."""
import os
import sys
from pathlib import Path
from drive_handoff import drive_client, upload_file
from youtube_uploader import youtube_client, upload_private

def main():
    code, filename = sys.argv[1:]
    if code not in {"hs", "es", "hl", "el"} or os.getenv("LEGACY_TEST") != "true":
        raise SystemExit("Legacy migration test authorization required")
    if os.getenv("PUBLISH", "false").lower() != "false" or os.getenv("SHORTS_PUBLIC_UPLOAD", "false").lower() != "false":
        raise SystemExit("Public upload must be disabled")
    path = Path(filename)
    if not path.is_file() or path.stat().st_size < 50000:
        raise SystemExit("Selected rendered video missing or unexpectedly small")
    folder = os.environ["GOOGLE_DRIVE_FOLDER_ID"]
    upload_file(drive_client(), folder, path)
    youtube = youtube_client()
    channels = youtube.channels().list(part="id", mine=True).execute().get("items", [])
    if len(channels) != 1:
        raise SystemExit("Exactly one authorized legacy channel required")
    run_id = os.environ["GITHUB_RUN_ID"]
    title = f"[MIGRATION TEST] {code.upper()} {run_id}"
    # Check the authenticated channel's uploads before creating a duplicate on retry.
    info = youtube.channels().list(part="contentDetails", mine=True).execute()["items"][0]
    playlist = info["contentDetails"]["relatedPlaylists"]["uploads"]
    recent = youtube.playlistItems().list(part="snippet,contentDetails", playlistId=playlist, maxResults=50).execute()
    matches = [x["contentDetails"]["videoId"] for x in recent.get("items", []) if x["snippet"].get("title") == title]
    if len(matches) > 1:
        raise SystemExit("Duplicate test uploads found")
    video_id = matches[0] if matches else upload_private(youtube, path, title, "Private workflow migration test. Not for public release.", privacy="private")
    result = youtube.videos().list(part="snippet,status", id=video_id).execute().get("items", [])
    if len(result) != 1 or result[0]["status"]["privacyStatus"] != "private" or result[0]["snippet"]["channelId"] != channels[0]["id"]:
        raise SystemExit("Private upload verification failed")
    print("Verified private test upload:", video_id, flush=True)
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
        f.write(f"Private migration test {code.upper()}: https://www.youtube.com/watch?v={video_id}\n")

if __name__ == "__main__":
    main()
