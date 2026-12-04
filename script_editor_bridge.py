"""Bridge human-reviewed script previews to a native-format export or local WAV/SRT audition."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import wave

from script_editor_preview import DRAMA_GENRE, LANGS, MAX_INPUT_BYTES, digest, finalize, object_

OFFLINE_VOICES = {"en": "en-us", "hi": "hi"}


def approved_handoff(envelope):
    value = object_(envelope, "input")
    review = value["review"]
    report = finalize(value["brief"], value["draft"], review)
    if report["status"] != "preview_script_approved":
        raise ValueError("Audio/export requires an independent human review on the exact draft and evidence")
    return report


def export(envelope):
    """Return lossless line manifests; never write live Shorts checkpoint files."""
    report = approved_handoff(envelope)
    handoff = report["preview_handoff"]
    draft = envelope["draft"]
    result = {"schema_version": 1, "status": "human_reviewed_preview_export",
              "format": envelope["brief"]["format"], "draft_digest": report["draft_digest"],
              "brief_digest": report["brief_digest"], "handoff_digest": report["preview_handoff_digest"],
              "ordered_lines": {lang: [{"id": row["id"], "act": row["act"], "text": row["tts"][lang]}
                                      for row in handoff["scenes"]] for lang in LANGS},
              "applied": False, "publish_allowed": False}
    if envelope["brief"]["genre"] == DRAMA_GENRE:
        # The old renderer schema cannot preserve mandatory on-screen labels.
        result["native_export_disabled"] = "Native renderer does not support mandatory staging overlays"
        result["reviewed_scene_manifest"] = handoff["scenes"]
    elif result["format"] == "shorts":
        from shorts_bilingual import validate_script

        bible = draft.get("visual_bible")
        if not bible:
            raise ValueError("Native Shorts export requires visual_bible in the reviewed draft")
        scripts = {}
        for lang in LANGS:
            script = {"title": handoff["titles"][lang], "visual_bible": bible, "beats": [
                {"beat_id": str(index), "narration": row["tts"][lang],
                 "image_prompt": (row["actor"] + ". " + row["visual_action"] + ". " +
                                  row["consequence"] + ". Art direction: " + bible),
                 "action": row["visual_action"]}
                for index, row in enumerate(handoff["scenes"], 1)]}
            validate_script(script, lang)
            scripts[lang] = script
        result["native_shorts_scripts"] = scripts
        result["native_shorts_digest"] = digest(scripts)
    return result


def timestamp(millis):
    hours, rest = divmod(millis, 3_600_000)
    minutes, rest = divmod(rest, 60_000)
    seconds, ms = divmod(rest, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{ms:03d}"


def offline_voice(text, lang, path):
    program = shutil.which("espeak-ng")
    if not program:
        raise ValueError("Install espeak-ng to create an offline script audition")
    subprocess.run([program, "-b", "1", "-v", OFFLINE_VOICES[lang], "--stdin", "-w", str(path)],
                   input=text.encode("utf-8"), capture_output=True, check=True, timeout=20)


def render_audio(envelope, output, *, synthesize=offline_voice):
    """Generate local audition assets from exact reviewed strings, no media API."""
    report = approved_handoff(envelope)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    handoff = report["preview_handoff"]
    rows = handoff["scenes"]
    durations, overlays = {}, {}
    for lang in LANGS:
        wav_folder = output / ("lines_" + lang)
        wav_folder.mkdir()
        offset, params, cues, measured = 0, None, [], []
        with wave.open(str(output / f"narration_{lang}.wav"), "wb") as combined:
            for index, row in enumerate(rows, 1):
                line = row["tts"][lang]
                if line != row["caption_source"][lang]:
                    raise ValueError("Reviewed TTS text and caption source diverged")
                wav = wav_folder / (row["id"] + ".wav")
                synthesize(line, lang, wav)
                with wave.open(str(wav), "rb") as track:
                    shape = (track.getnchannels(), track.getsampwidth(), track.getframerate())
                    count = track.getnframes()
                    if shape[0] != 1 or shape[1] != 2 or not 8000 <= shape[2] <= 48000:
                        raise ValueError("Unexpected offline narration WAV format")
                    if not 0 < count <= shape[2] * 40:
                        raise ValueError("Empty or excessively long line audition")
                    if params is None:
                        params = shape
                        combined.setnchannels(shape[0])
                        combined.setsampwidth(shape[1])
                        combined.setframerate(shape[2])
                    elif params != shape:
                        raise ValueError("Offline WAV formats diverged in one language")
                    frames = track.readframes(count)
                    if len(frames) != count * shape[0] * shape[1]:
                        raise ValueError("Truncated offline narration WAV")
                    span = [round(offset * 1000 / shape[2]), round((offset + count) * 1000 / shape[2])]
                    if span[1]<=span[0]:
                        raise ValueError("Line is too short for an SRT cue")
                    cues.extend((str(index), f"{timestamp(span[0])} --> {timestamp(span[1])}",
                                 row["caption_source"][lang], ""))
                    combined.writeframesraw(frames)
                    measured.append({"id": row["id"], "start_ms": span[0], "end_ms": span[1],
                                     "text_digest": digest(line)})
                    offset += count
        (output / f"captions_{lang}.srt").write_text("\n".join(cues)+"\n", encoding="utf-8")
        durations[lang] = measured
        overlays[lang] = [
            {"id": row["id"], "text": row["required_on_screen_label"][lang],
             "start_ms": timing["start_ms"], "end_ms": timing["end_ms"]}
            for row, timing in zip(rows, measured) if row["required_on_screen_label"]]
        if overlays[lang]:
            overlay_cues = []
            for i, item in enumerate(overlays[lang], 1):
                overlay_cues.extend((str(i),
                    f'{timestamp(item["start_ms"])} --> {timestamp(item["end_ms"])}',
                    item["text"], ""))
            (output / f"required_on_screen_labels_{lang}.srt").write_text(
                "\n".join(overlay_cues) + "\n", encoding="utf-8")
    result = {"schema_version": 1, "status":"offline_audio_preview_only",
              "audio_engine": "espeak-ng (local read-aloud voice, not production)",
              "brief_digest": report["brief_digest"], "draft_digest": report["draft_digest"],
              "handoff_digest": report["preview_handoff_digest"], "lines": durations,
              "required_on_screen_overlays": overlays,
              "applied": False, "publish_allowed": False}
    (output / "audition_report.json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("export","render_audio"))
    p.add_argument("--output", type=Path, help="New local folder for render_audio")
    args = p.parse_args()
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT_BYTES+1)
        if not raw or len(raw) > MAX_INPUT_BYTES:
            raise ValueError("Input JSON is missing or exceeds the preview limit")
        envelope = json.loads(raw)
        if args.mode == "export":
            result = export(envelope)
        elif args.output is not None:
            result = render_audio(envelope, args.output)
        else:
            raise ValueError("render_audio needs a new --output folder")
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (KeyError, OSError, ValueError, TypeError, RecursionError, subprocess.SubprocessError) as exc:
        p.exit(2, f"script preview bridge: {exc}\n")


if __name__ == "__main__":
    main()
