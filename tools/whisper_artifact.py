"""Prepare owned media and compare the Roman-bath transcription demo."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unicodedata
import wave

SUFFIXES = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".mp4", ".webm", ".mov", ".mkv", ".aac", ".opus"}


def prepare(root, target):
    root = root.resolve()
    relative = os.getenv("MEDIA_PATH")
    if relative:
        p = Path(relative)
        if p.is_absolute() or ".." in p.parts:
            raise SystemExit("media_path must stay inside the selected artifact.")
        files = [root / p]
    else:
        files = [p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in SUFFIXES]
    if len(files) != 1:
        raise SystemExit("Artifact must contain exactly one media file or supply media_path.")
    source = files[0]
    if (not source.is_file() or source.is_symlink() or not source.resolve().is_relative_to(root)
            or source.suffix.lower() not in SUFFIXES or not 0 < source.stat().st_size <= 300 * 1024**2):
        raise SystemExit("Input must be a supported media file within the artifact (max 300 MiB).")
    allowed_formats = "aac,flac,matroska,webm,mov,mp3,ogg,wav"
    subprocess.run([
        "ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe",
        "-format_whitelist", allowed_formats, "-i", str(source.resolve()), "-map", "0:a:0",
        "-t", "7201", "-vn", "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(target),
    ], check=True)
    with wave.open(str(target), "rb") as audio:
        seconds = audio.getnframes() / audio.getframerate()
    if not 0.25 <= seconds <= 7200:
        raise SystemExit("Audio must be between 0.25 seconds and two hours.")
    print(f"Audio duration: {seconds:.2f}s")


def words(value):
    normalized = unicodedata.normalize("NFC", value)
    return "".join(" " if unicodedata.category(c)[0] in "PS" else c for c in normalized).split()


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, token in enumerate(a, 1):
        previous, row = row, [i]
        for j, other in enumerate(b, 1):
            row.append(min(row[-1] + 1, previous[j] + 1, previous[j - 1] + (token != other)))
    return row[-1]


def stamp(value):
    h, m, s, ms = map(int, re.split(r"[:,.]", value))
    return h * 3600 + m * 60 + s + ms / 1000


def cues(path):
    hits = re.findall(r"(\d{2}:\d{2}:\d{2}[,.]\d{3}) --> (\d{2}:\d{2}:\d{2}[,.]\d{3})",
                      path.read_text(encoding="utf-8-sig"))
    spans = [(stamp(a), stamp(b)) for a, b in hits]
    if not spans or any(a >= b for a, b in spans) or spans != sorted(spans):
        raise SystemExit("No valid ordered subtitle timings found.")
    return spans


def compare(brief, reference_srt, output):
    expected = "\n".join(beat["narration"] for beat in json.loads(brief.read_text(encoding="utf-8"))["beats"])
    observed = (output / "transcript.txt").read_text(encoding="utf-8").strip()
    source, transcribed = cues(reference_srt), cues(output / "transcript.srt")
    refs = words(expected)
    edits = distance(refs, words(observed))
    print(f"Metric: Hindi word edits: {edits}/{len(refs)} ({100 * edits / len(refs):.1f}% WER; punctuation ignored).")
    print(f"Metric: Timing comparison, first cue offset {transcribed[0][0]-source[0][0]:+.2f}s; last cue offset {transcribed[-1][1]-source[-1][1]:+.2f}s.")
    print(f"Metric: {len(transcribed)} inferred cues vs {len(source)} original cues; internal cue boundaries may differ.")
    print(f"\nApproved narration:\n{expected}\n\nWhisper output:\n{observed}")


if __name__ == "__main__":
    operation, *args = sys.argv[1:]
    {"prepare": prepare, "compare": compare}[operation](*map(Path, args))
