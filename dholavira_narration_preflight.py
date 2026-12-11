"""Validate the frozen Dholavira EN/HI narration without image requests or uploads."""
import hashlib
import json
import math
import os
from pathlib import Path

import captioning
import compact_explainer as compact
import documentary_enhancements as enh
import documentary_v2 as documentary
import script_narration as spoken

KEY = "809ec6d7c2276f2da760415bb1c3145730a2a3e12210d407d180d1d998cc24c9"
TITLE = "How an Ancient City Stored Water in the Rann of Kutch"


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main():
    if os.getenv("PUBLISH") != "false":
        raise RuntimeError("Narration preflight must be private")
    out = documentary.OUT
    pinned = read(out / "compact_storyboard.json")
    evidence = compact.evidence_rows(os.environ["COMPACT_SOURCE_BRIEF"])
    key = hashlib.sha256(compact.make_prompt("ancient-history-explainer", TITLE, evidence).encode()).hexdigest()
    if key != KEY or pinned.get("key") != KEY or pinned.get("sources") != evidence:
        raise RuntimeError("Opening evidence changed")
    if pinned["result"] != read("ops/dec11-dholavira-storyboard.json"):
        raise RuntimeError("Opening storyline changed")
    if not (out / "opening_report.json").is_file():
        raise RuntimeError("Frozen opening report missing")
    en = [row["narration"] for row in compact.validate(pinned["result"], evidence)]
    hi = read("ops/dec11-dholavira-hindi.json")
    if len(en) != len(hi) or len(hi) != 9 or any(
        not isinstance(text, str) or not 35 <= len(text.split()) <= 90
        or not any("\u0900" <= c <= "\u097f" for c in text) for text in hi
    ):
        raise ValueError("Reviewed Hindi scene count or format is invalid")
    spoken.finalize_script(en, out / "script_audit.json")
    manifests = {lang: spoken.narration_manifest(lines, out / f"narration_plan_{lang}.json", lang=lang)
                 for lang, lines in (("en", en), ("hi", hi))}
    en_audio, en_lengths = documentary.audio(en, spoken_scenes=[r["spoken_text"] for r in manifests["en"]])
    hi_audio, hi_lengths = enh.hindi_audio_with_durations(
        [r["spoken_text"] for r in manifests["hi"]], documentary.WORK, out
    )
    checks = {}
    for lang, lines, audio, lengths in (("en", en, en_audio, en_lengths), ("hi", hi, hi_audio, hi_lengths)):
        if len(lengths) != 9 or any(not math.isfinite(n) or n <= 0 for n in lengths):
            raise ValueError("Unusable measured narration")
        runtime = sum(lengths)
        print(f"Dholavira {lang} narration: {runtime:.2f} seconds", flush=True)
        compact.check_runtime(runtime)
        path = captioning.save_srt(lines, lengths, out / f"captions_{lang}.srt")
        checks[lang] = {"runtime_seconds": runtime, "scene_seconds": lengths,
                        "narration_sha256": hashlib.sha256(audio.read_bytes()).hexdigest(),
                        "captions": captioning.validate_srt(path, runtime)}
    (out / "dholavira_narration_preflight.json").write_text(
        json.dumps({"evidence_key": KEY, "title": TITLE, "tracks": checks}, ensure_ascii=False, indent=2),
        encoding="utf-8")


if __name__ == "__main__":
    main()
