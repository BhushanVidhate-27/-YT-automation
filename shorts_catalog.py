"""Select a source-backed Shorts episode and lock its bilingual narration."""
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

CATALOG = Path(__file__).with_name("shorts_catalog") / "episodes.json"
LANGS = ("en", "hi")


def catalog():
    episodes = json.loads(CATALOG.read_text(encoding="utf-8"))
    if not episodes or len({row["id"] for row in episodes}) != len(episodes):
        raise ValueError("The Shorts catalog is empty or contains duplicate episode IDs")
    for episode in episodes:
        build(episode)
    return episodes


def build(episode):
    key = episode["id"]
    sources = episode["source_urls"]
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key):
        raise ValueError("Invalid catalog ID")
    if not sources or any(urlsplit(url).scheme != "https" or not urlsplit(url).hostname for url in sources):
        raise ValueError("Every episode needs an HTTPS source")
    if not 7 <= len(episode["beats"]) <= 10:
        raise ValueError("A catalog episode needs seven to ten beats")
    scripts = {}
    for lang, index in (("en", 0), ("hi", 1)):
        title = episode["titles"][lang]
        if not 1 <= len(title) <= 85:
            raise ValueError("Catalog title length must fit YouTube packaging")
        beats = [
            {"beat_id": str(i), "narration": row[index],
             "image_prompt": row[2], "action": row[3]}
            for i, row in enumerate(episode["beats"], start=1)
        ]
        if any(not all(value.strip() for value in beat.values()) or
               not 5 <= len(beat["narration"].split()) <= 14 for beat in beats):
            raise ValueError("Invalid catalog beat length or direction")
        if lang == "hi" and any(not re.search(r"[\u0900-\u097f]", beat["narration"]) for beat in beats):
            raise ValueError("Expected Devanagari narration")
        scripts[lang] = {"title": title, "visual_bible": episode["visual_bible"], "beats": beats}
    payload = json.dumps(episode, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    brief = {"topic": episode["topic"], "catalog_id": key,
             "source_urls": sources, "catalog_sha256": hashlib.sha256(payload).hexdigest()}
    return brief, scripts


def select(reserved, topics):
    if episode := next((e for e in catalog() if e["id"] not in reserved and
                       normalized(e["topic"]) not in topics), None):
        return build(episode)
    raise RuntimeError("No unused Shorts catalog episodes remain. Add another source-backed episode.")


def normalized(topic):
    return " ".join(re.findall(r"\w+", topic.casefold()))


def validate_lock(brief, scripts=None):
    episode = next((e for e in catalog() if e["id"] == brief.get("catalog_id")), None)
    if episode is None:
        raise ValueError("Production requires a known source-backed catalog episode")
    expected_brief, expected_scripts = build(episode)
    if brief != expected_brief or (scripts is not None and scripts != expected_scripts):
        raise ValueError("Saved facts or narration differ from the catalog version")
    return expected_scripts
