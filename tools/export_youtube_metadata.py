"""Export public upload titles and descriptions via the official YouTube API."""
import datetime as dt
import json
import os
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

API = "https://www.googleapis.com/youtube/v3/"
READ_SCOPE = "https://www.googleapis.com/auth/youtube.readonly"
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")

def handle_for(value):
    value = value.strip()
    if "://" in value:
        url = urlsplit(value)
        if url.scheme != "https" or url.netloc.lower() not in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
            raise ValueError("Use a YouTube handle or official channel URL")
        value = url.path.strip("/")
    value = value.lstrip("@")
    if not 3 <= len(value) <= 30 or not re.fullmatch(r"[\w.-]+", value):
        raise ValueError("Invalid YouTube handle")
    return "@" + value

def open_json(req, label):
    try:
        with urlopen(req, timeout=25) as response:
            return json.load(response)
    except HTTPError as exc:
        reason = ""
        try:
            error = json.load(exc).get("error", {})
            if isinstance(error, dict):
                reason = next(iter(error.get("errors", [])), {}).get("reason", "")
            elif isinstance(error, str):
                reason = error
        except (ValueError, AttributeError):
            pass
        if not re.fullmatch(r"[A-Za-z0-9_-]{0,80}", reason):
            reason = ""
        raise RuntimeError(f"{label} returned HTTP {exc.code} {reason}".strip()) from None
    except (URLError, TimeoutError):
        raise RuntimeError(f"Network error connecting to {label}") from None

def api_reader():
    key = os.getenv("YOUTUBE_DATA_API_KEY", "").strip()
    headers = {"Accept": "application/json"}
    if not key:
        creds = {field: os.getenv("YOUTUBE_" + field.upper(), "").strip()
                 for field in ("client_id", "client_secret", "refresh_token")}
        if not all(creds.values()):
            raise RuntimeError("No YouTube Data API key or existing read credentials configured")
        auth = open_json(Request(
            "https://oauth2.googleapis.com/token",
            data=urlencode(dict(creds, scope=READ_SCOPE, grant_type="refresh_token")).encode("ascii"),
            headers={"Content-Type":"application/x-www-form-urlencoded"},
        ), "YouTube OAuth")
        if "access_token" not in auth:
            raise RuntimeError("OAuth response had no access token")
        headers["Authorization"] = "Bearer " + auth["access_token"]

    def get(name, **params):
        if key:
            params["key"] = key
        return open_json(Request(API + name + "?" + urlencode(params), headers=headers), name)
    return get

def fetch_channel(get, handle):
    data = get("channels", part="snippet,contentDetails,statistics", forHandle=handle)
    channels = data.get("items", [])
    if len(channels) != 1:
        raise RuntimeError("Could not uniquely resolve the channel")
    channel = channels[0]
    uploads = channel["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, seen_ids, tokens = [], set(), set()
    token = None
    while True:
        query = {"part":"contentDetails", "playlistId":uploads, "maxResults":50}
        if token:
            query["pageToken"] = token
        page = get("playlistItems", **query)
        for item in page.get("items", []):
            vid = item.get("contentDetails", {}).get("videoId", "")
            if VIDEO_ID.fullmatch(vid) and vid not in seen_ids:
                ids.append(vid)
                seen_ids.add(vid)
        token = page.get("nextPageToken")
        if not token:
            break
        if token in tokens:
            raise RuntimeError("Uploads pagination repeated a token")
        tokens.add(token)
    rows = []
    for offset in range(0, len(ids), 50):
        response = get("videos", part="snippet,status", id=",".join(ids[offset:offset+50]))
        for item in response.get("items", []):
            snippet = item["snippet"]
            if (item["id"] not in seen_ids or snippet["channelId"] != channel["id"]
                    or item.get("status", {}).get("privacyStatus") != "public"):
                continue
            rows.append({"title": snippet["title"], "description": snippet.get("description", ""),
                         "published": snippet.get("publishedAt", ""), "id": item["id"]})
    rows.sort(key=lambda row:(row["published"],row["id"]), reverse=True)
    if not rows:
        raise RuntimeError("No public uploads returned; no empty file produced")
    return channel, rows, len(ids)

def format_export(channel, rows, discovered, handle):
    date = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    head = [f"{channel['snippet']['title']} ({handle})", f"https://www.youtube.com/channel/{channel['id']}",
            f"Exported {date} | {len(rows)} public uploads",
            f"YouTube uploads playlist: {discovered} accessible unique IDs; {discovered-len(rows)} not returned as public.",
            "Public uploads only. Private, deleted, unlisted, or otherwise unavailable videos are excluded.",
            "Titles and descriptions are shown as provided. Blank descriptions are marked."]
    blocks = ["\n".join(head)]
    for number, row in enumerate(rows, 1):
        blocks.append(f"{number}. {row['title']}\nhttps://www.youtube.com/watch?v={row['id']}\n"
                      f"Published: {row['published'] or 'Not provided'}\n\n"
                      f"{row['description'] or '[No description]'}")
    return ("\n\n" + "=" * 72 + "\n\n").join(blocks) + "\n"

def main():
    try:
        handle = handle_for(os.getenv("CHANNEL_HANDLE", "@factradar-1888"))
        channel, rows, discovered = fetch_channel(api_reader(), handle)
        root = Path("youtube-metadata")
        root.mkdir(exist_ok=True)
        filename = re.sub(r"[^A-Za-z0-9_-]+", "-", handle[1:].lower()).strip("-") or "channel"
        path = root / f"{filename}-titles-and-descriptions.txt"
        path.write_text(format_export(channel, rows, discovered, handle), encoding="utf-8")
        print(f"Public video metadata: exported={len(rows)} playlist_ids={discovered}")
    except (ValueError, RuntimeError, KeyError) as err:
        sys.exit(f"Export stopped: {err}")

if __name__ == "__main__":
    main()
