"""Visual-first editorial contract and offline, age-matched Shorts diagnostics."""
import argparse
import hashlib
import json
import math
import re
from statistics import median

VERSION = "visual-first-v1"
ANGLES = ("odd_visual", "instant_problem", "unexpected_choice")
LANGUAGES = ("en", "hi")
FIELDS = ("en", "hi", "visual", "action")
INTRO_OR_CTA = re.compile(
    r"\b(?:welcome back|in this video|thanks for watching|like and subscribe|"
    r"subscribe to (?:my|our|the) channel|follow for more)\b|"
    r"इस वीडियो में|सब्सक्राइब|लाइक और शेयर|देखने के लिए धन्यवाद",
    re.IGNORECASE,
)

RULES = """Visual-first opening experiment (required for this new story):
Write the eight-beat story and its factual payoff first. Then return three original
alternate openings for that same story in the additional top-level hook_options
array, each with angle,
en, hi, visual and action. Use each angle once: odd_visual (striking object in
use), instant_problem (recognizable problem already in progress), unexpected_choice
(a visible choice with a real consequence). All three must show a different visible
action on frame one, work with sound off, and state the curiosity or stakes in
both languages without assuming knowledge of names or dates. Use natural 7–10
spoken words per language, one directly depictable action, and concrete visual
and action descriptions with the same bounds as the body beats. No title cards,
wide establishing setup, greeting, invented archaeology, or promised answer the
body cannot deliver. Put the strongest option's angle in selected_hook; prefer
first-frame clarity and honest fit with beat 2 and the payoff. beats[0] is replaced
by that option. All other beats stay unchanged. In beat 8 resolve the opening's
question or tension with a visually clear payoff; no CTA, teaser or sign-off.
Show supplied evidence honestly; never style an interpretation as archival proof."""


def writer_response_schema():
    """Small structured-output contract; local validators still enforce quality."""
    fields = {
        "en": {"type": "string", "description": "Natural spoken English"},
        "hi": {"type": "string", "description": "Conversational spoken Hindi in Devanagari"},
        "visual": {"type": "string", "description": "40–160 characters: one visible scene"},
        "action": {"type": "string", "description": "25–130 characters: concrete physical action"},
    }
    beat = {"type": "object", "properties": fields, "required": list(fields)}
    hook = {"type": "object", "properties": {
        "angle": {"type": "string", "enum": list(ANGLES)}, **fields
    }, "required": ["angle", *fields]}
    props = {
        "title_en": {"type": "string"},
        "title_hi": {"type": "string"},
        "visual_bible": {"type": "string"},
        "beats": {"type": "array", "items": beat, "description": "Exactly eight beats"},
        "hook_options": {"type": "array", "items": hook, "description": "Exactly three distinct hooks, one per angle"},
        "selected_hook": {"type": "string", "enum": list(ANGLES)},
    }
    return {"type": "object", "properties": props, "required": list(props)}


def _normalized(s):
    # Preserve accents and Devanagari marks; Unicode \w does not keep them all.
    return " ".join("".join(" " if c in ".,!?।—–:;…\"'" else c
                            for c in s.casefold()).split())


def _bounded(row, key, low, high):
    value = row.get(key)
    if not isinstance(value, str) or not low <= len(value.strip()) <= high:
        raise ValueError(f"Invalid opening {key} length")
    return value.strip()


def choose_opening(raw):
    """Return a copy with the selected bilingual opening in beat one."""
    options = raw.get("hook_options")
    selected = raw.get("selected_hook")
    if not isinstance(options, list) or len(options) != len(ANGLES):
        raise ValueError("Return exactly three hook options")
    by_angle = {}
    for option in options:
        if not isinstance(option, dict):
            raise ValueError("Hook option must be an object")
        angle = option.get("angle")
        if angle not in ANGLES or angle in by_angle:
            raise ValueError("Use each hook angle once")
        row = {"visual": _bounded(option, "visual", 40, 160),
               "action": _bounded(option, "action", 25, 130)}
        for lang in LANGUAGES:
            line = _bounded(option, lang, 1, 160)
            if not 7 <= len(line.split()) <= 10 or INTRO_OR_CTA.search(line):
                raise ValueError("Opening needs 7–10 words with no greeting or CTA")
            if lang == "hi" and not re.search(r"[\u0900-\u097f]", line):
                raise ValueError("Hindi opening must use Devanagari")
            row[lang] = line
        by_angle[angle] = row
    for field in FIELDS:
        if len({_normalized(row[field]) for row in by_angle.values()}) != len(ANGLES):
            raise ValueError(f"Hook options must differ in {field}")
    if not isinstance(selected, str) or selected not in by_angle:
        raise ValueError("Select one of the three hook angles")
    beats = raw.get("beats")
    if not isinstance(beats, list) or len(beats) != 8 or not isinstance(beats[-1], dict):
        raise ValueError("Visual-first story requires eight beats")
    for lang in LANGUAGES:
        ending = _bounded(beats[-1], lang, 1, 240)
        if INTRO_OR_CTA.search(ending):
            raise ValueError("End on the payoff, not a sign-off or CTA")
    return dict(raw, beats=[dict(by_angle[selected]), *beats[1:]])


def make_lock(angle, scripts):
    if angle not in ANGLES:
        raise ValueError("Unknown visual-first angle")
    # Byte-stable across Drive recovery. Older plans have no visual-first lock.
    beats = {lang: scripts[lang]["beats"] for lang in LANGUAGES}
    encoded = json.dumps(beats, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return {"version": VERSION, "angle": angle,
            "beats_sha256": hashlib.sha256(encoded.encode("utf-8")).hexdigest()}


def verify_lock(lock, scripts):
    if not isinstance(lock, dict) or lock != make_lock(lock.get("angle"), scripts):
        raise ValueError("Visual-first story changed after editorial approval")


def _comparable(row):
    if not isinstance(row, dict) or not isinstance(row.get("id"), str) or not re.fullmatch(r"[A-Za-z0-9_-]{11}", row["id"]):
        raise ValueError("Provide the exact video ID for each observation")
    for name in ("channel", "language", "window"):
        if not isinstance(row.get(name), str) or not row[name].strip():
            raise ValueError(f"Missing {name}")
    if (row["language"] not in LANGUAGES or row.get("complete") is not True
            or row.get("surface") != "shorts_feed"):
        raise ValueError("Use completed Shorts feed observations for English or Hindi")
    for key in ("age_hours", "duration_seconds"):
        value = row.get(key)
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise ValueError(f"Invalid {key}")
    if type(row.get("feed_exposures")) is not int or row["feed_exposures"] < 1:
        raise ValueError("Provide shown-in-feed exposure count")
    for key in ("stayed_to_watch_pct", "retention_at_3s_pct"):
        value = row.get(key)
        if value is not None and (type(value) not in (int, float) or not math.isfinite(value)
                                  or value < 0 or (key == "stayed_to_watch_pct" and value > 100)):
            raise ValueError(f"Invalid {key}")
    return row


def compare_trial(trial, baselines):
    """Compare identical age/window/channel/language; output deltas, never a verdict."""
    trial = _comparable(trial)
    keys = ("channel", "language", "window", "age_hours", "surface")
    matched = [_comparable(row) for row in baselines
               if isinstance(row, dict) and all(row.get(k) == trial[k] for k in keys)
               and row.get("complete") is True]
    ids = [trial["id"], *(row["id"] for row in matched)]
    if len(set(ids)) != len(ids):
        raise ValueError("Trial and matched baselines must be distinct Shorts")
    matched = [row for row in matched
               if abs(row["duration_seconds"] - trial["duration_seconds"]) <= 10
               and row["feed_exposures"] >= 100]
    metrics = {}
    for key in ("stayed_to_watch_pct", "retention_at_3s_pct"):
        observations = [row[key] for row in matched if row.get(key) is not None]
        if trial["feed_exposures"] >= 100 and trial.get(key) is not None and len(observations) >= 3:
            center = median(observations)
            metrics[key] = {"baseline_median_pct": center,
                            "trial_pct": trial[key],
                            "delta_points": round(trial[key] - center, 2),
                            "baseline_count": len(observations)}
    return {"matched_baselines": len(matched), "metrics": metrics,
            "status": "descriptive_only" if metrics else "insufficient_comparable_data",
            "causal_claim": False, "schedule_change": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", type=argparse.FileType("r", encoding="utf-8"))
    args = parser.parse_args()
    payload = json.load(args.observations)
    print(json.dumps(compare_trial(payload["trial"], payload["baselines"]), indent=2))


if __name__ == "__main__":
    main()
