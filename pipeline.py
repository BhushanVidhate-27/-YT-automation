"""Original-history documentary prototype; publishing opt-in."""
import json
import os
import random
import subprocess
import time
from pathlib import Path
from urllib.parse import quote

import requests

OUT = Path("output")
OUT.mkdir(exist_ok=True)
TOPICS = [
    "How the Library of Alexandria changed ancient scholarship",
    "The engineering behind Roman aqueducts",
    "How the Indus Valley cities managed water",
    "The rise and decline of the Mali Empire",
    "The history of the Silk Road trade networks",
]
HEADERS = {"User-Agent": "HistoryDocumentaryBot/0.1 (educational prototype)"}


def script_for(topic):
    base = os.environ["MODEL_BASE_URL"].rstrip("/")
    key = os.environ["MODEL_API_KEY"]
    model = os.environ["MODEL_NAME"]
    prompt = (
        "Write an original, accurate, engaging history documentary about: " + topic +
        ". Target approximately 1250-1400 spoken words. Avoid invented quotations and "
        "uncertain claims stated as fact. Return JSON object with title, narration, "
        "description, image_search_terms (array of 8 concise historic subjects), "
        "sources_to_verify (array of references). Do not imitate any YouTube script."
    )
    last_error = None
    for attempt in range(3):
        try:
            r = requests.post(
                base + "/chat/completions",
                headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
                json={"model": model, "messages": [{"role": "user", "content": prompt}],
                      "response_format": {"type": "json_object"}},
                timeout=180,
            )
            r.raise_for_status()
            content = r.json()["choices"][0]["message"]["content"]
            return json.loads(content)
        except requests.RequestException as error:
            last_error = error
            status = getattr(error.response, "status_code", None)
            if status not in {429, 500, 502, 503, 504, 524} and status is not None:
                raise
            if attempt < 2:
                time.sleep(5 * (attempt + 1))
    raise last_error

def commons_image(term, idx):
    api = "https://commons.wikimedia.org/w/api.php"
    data = requests.get(api, params={
        "action": "query", "generator": "search", "gsrsearch": term,
        "gsrnamespace": 6, "gsrlimit": 12, "prop": "imageinfo",
        "iiprop": "url|extmetadata", "iiurlwidth": 1280, "format": "json",
    }, headers=HEADERS, timeout=35).json()
    for page in data.get("query", {}).get("pages", {}).values():
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        license_name = meta.get("LicenseShortName", {}).get("value", "")
        # Conservative automatic allowlist; attribution still required.
        if license_name not in {"CC0", "Public domain", "CC BY-SA 4.0", "CC BY 4.0"}:
            continue
        url = info.get("thumburl") or info.get("url", "")
        if not url.lower().split("?")[0].endswith((".jpg", ".jpeg", ".png")):
            continue
        try:
            response = requests.get(url, headers=HEADERS, timeout=45)
            response.raise_for_status()
            if not response.headers.get("Content-Type", "").startswith("image/"):
                continue
            path = OUT / f"image_{idx:02d}.jpg"
            from PIL import Image
            from io import BytesIO
            Image.open(BytesIO(response.content)).convert("RGB").save(path, quality=88)
            return path, {"title": page["title"], "license": license_name,
                          "source": info.get("descriptionurl", url),
                          "artist": meta.get("Artist", {}).get("value", "")}
        except (requests.RequestException, OSError):
            continue
    return None, None


def narrate(text):
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline
    pipeline = KPipeline(lang_code="a")
    chunks = []
    for _, _, audio in pipeline(text, voice="af_heart", speed=1):
        chunks.append(audio)
    if not chunks:
        raise RuntimeError("Kokoro produced no speech")
    path = OUT / "narration.wav"
    sf.write(path, np.concatenate(chunks), 24000)
    return path


def render(images, audio):
    import soundfile as sf
    duration = sf.info(str(audio)).duration
    if not images:
        raise RuntimeError("No suitably licensed Wikimedia images found")
    segment = duration / len(images)
    clips = []
    for i, img in enumerate(images):
        clip = OUT / f"clip_{i:02d}.mp4"
        subprocess.run([
            "ffmpeg", "-y", "-loop", "1", "-i", str(img), "-t", str(segment + 0.1),
            "-vf", "scale=1280:720:force_original_aspect_ratio=decrease,"
                   "pad=1280:720:(ow-iw)/2:(oh-ih)/2,format=yuv420p",
            "-r", "24", "-c:v", "libx264", "-preset", "veryfast", str(clip),
        ], check=True, stdout=subprocess.DEVNULL)
        clips.append(clip)
    concat = OUT / "concat.txt"
    concat.write_text("".join(f"file '{p.name}'\n" for p in clips))
    video = OUT / "documentary.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat),
        "-i", str(audio), "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
        "-shortest", str(video),
    ], check=True)
    return video


def upload(video, title, description):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    youtube = build("youtube", "v3", credentials=creds)
    result = youtube.videos().insert(
        part="snippet,status",
        body={"snippet": {"title": title[:100], "description": description[:4900],
                          "categoryId": "27"},
              "status": {"privacyStatus": "private"}},
        media_body=MediaFileUpload(str(video), mimetype="video/mp4", resumable=True),
    ).execute()
    print("Uploaded private video:", result["id"])


def main():
    topic = random.choice(TOPICS)
    data = script_for(topic)
    narration = data["narration"]
    if len(narration.split()) < 900:
        raise ValueError("Narration too short for intended documentary")
    (OUT / "script.json").write_text(json.dumps(data, indent=2))
    terms = data.get("image_search_terms", [])[:12]
    images, credits = [], []
    for i, term in enumerate(terms):
        image, credit = commons_image(term, i)
        if image:
            images.append(image)
            credits.append(credit)
    (OUT / "image_credits.json").write_text(json.dumps(credits, indent=2))
    if len(images) < 4:
        raise RuntimeError("Insufficient licensed imagery; refusing to render")
    audio = narrate(narration)
    video = render(images, audio)
    if os.getenv("PUBLISH", "false").lower() == "true":
        raise RuntimeError("Publishing intentionally blocked pending manual source and licensing review")
    print("Generated:", video)


if __name__ == "__main__":
    main()
