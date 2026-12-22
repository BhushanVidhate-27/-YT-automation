"""Export an existing caption track using authorized YouTube Data API access."""
import html
import json
import os
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

API = "https://youtube.googleapis.com/youtube/v3"
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
LANGUAGE = re.compile(r"[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*")
TIMING = re.compile(r"(\d{2,}:\d{2}:\d{2},\d{3})[ \t]+-->[ \t]+\d{2,}:\d{2}:\d{2},\d{3}(?:[ \t]+.*)?")
MAX_BYTES = 8 * 1024 * 1024
CREDENTIALS = ("TRANSCRIPT_CLIENT_ID", "TRANSCRIPT_CLIENT_SECRET", "TRANSCRIPT_REFRESH_TOKEN")


def parse_video(value):
    value = value.strip()
    if VIDEO_ID.fullmatch(value):
        return value
    url = urlsplit(value)
    parts = url.path.strip("/").split("/")
    if url.scheme == "https" and url.netloc == "youtu.be" and len(parts) == 1:
        candidate = parts[0]
    elif url.scheme == "https" and url.netloc in {"youtube.com", "www.youtube.com", "m.youtube.com"}:
        candidates = parse_qs(url.query).get("v", [])
        if url.path == "/watch" and len(candidates) == 1:
            candidate = candidates[0]
        elif len(parts) == 2 and parts[0] in {"shorts", "live", "embed"}:
            candidate = parts[1]
        else:
            candidate = ""
    else:
        candidate = ""
    if not VIDEO_ID.fullmatch(candidate):
        raise ValueError("Enter a YouTube video URL or an 11-character video ID.")
    return candidate


class NoRedirect(HTTPRedirectHandler):
    """Do not send credentials to a redirected URL."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(url, purpose, token=None, data=None):
    req = Request(url, data=urlencode(data).encode() if data else None)
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with build_opener(NoRedirect()).open(req, timeout=25) as response:
            payload = response.read(MAX_BYTES + 1)
    except HTTPError as exc:
        message = f"{purpose} returned HTTP {exc.code}."
        if exc.code in {401, 403}:
            message += " Check YouTube API access, quota, caption-edit permission, and OAuth scope youtube.force-ssl."
        elif exc.code == 404:
            message += " Check that the video or caption exists and is accessible to this account."
        raise ValueError(message) from None
    except (URLError, TimeoutError):
        raise ValueError(purpose + " could not reach Google. Try again later.") from None
    if len(payload) > MAX_BYTES:
        raise ValueError(purpose + " exceeded the 8 MiB response limit.")
    return payload


def select_track(items, language):
    choices = []
    for item in items:
        s = item["snippet"]
        code = s.get("language", "")
        kind = s.get("trackKind")
        if (not LANGUAGE.fullmatch(code) or not item.get("id") or s.get("isDraft")
                or s.get("status") != "serving" or kind not in {"standard", "ASR"}):
            continue
        code = code.lower()
        if code == language:
            rank = 0
        elif "-" not in language and code.split("-")[0] == language:
            rank = 1
        else:
            continue
        choices.append((rank, kind == "ASR", code, item["id"]))
    if not choices:
        raise ValueError(f"No downloadable caption track found matching language '{language}'.")
    return min(choices)[-1]


def transcript_from_srt(payload):
    raw = payload.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    lines = []
    for block in re.split(r"\n[ \t]*\n", raw.strip()):
        rows = block.splitlines()
        if len(rows) < 3 or not rows[0].strip().isdigit():
            continue
        match = TIMING.fullmatch(rows[1].strip())
        if match:
            words = html.unescape(re.sub(r"</?(?:b|i|u|font)\b[^>]*>", "", " ".join(line.strip() for line in rows[2:]), flags=re.I)).strip()
            if words:
                lines.append(f"[{match[1].replace(',', '.')}] {words}")
    if not lines:
        raise ValueError("YouTube did not return a non-empty SubRip caption file.")
    return "\n".join(lines) + "\n"


def export(video, language, credentials, output):
    token = json.loads(request(
        "https://oauth2.googleapis.com/token", "OAuth refresh",
        data=dict(zip(("client_id", "client_secret", "refresh_token"), credentials),
                  grant_type="refresh_token"),
    )).get("access_token")
    if not token:
        raise ValueError("Google did not return an access token.")
    query = urlencode({"part": "snippet", "videoId": video})
    tracks = json.loads(request(f"{API}/captions?{query}", "Caption listing", token)).get("items", [])
    track_id = select_track(tracks, language)
    srt = request(f"{API}/captions/{quote(track_id, safe='')}?tfmt=srt", "Caption download", token)
    transcript = transcript_from_srt(srt)
    output.mkdir(parents=True, exist_ok=True)
    (output / "captions.srt").write_bytes(srt)
    (output / "transcript.txt").write_text(transcript, encoding="utf-8")


def main():
    try:
        video = parse_video(os.environ.get("TRANSCRIPT_VIDEO", ""))
        language = os.environ.get("TRANSCRIPT_LANGUAGE", "en").strip().lower()
        if not LANGUAGE.fullmatch(language):
            raise ValueError("Enter a caption language such as en, en-US, or hi.")
        credentials = tuple(os.getenv(k, "") for k in CREDENTIALS)
        if not all(credentials):
            raise ValueError("Configure all three TRANSCRIPT_* GitHub secrets first. See docs/youtube-transcript.md.")
        export(video, language, credentials, Path("transcript-output"))
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
