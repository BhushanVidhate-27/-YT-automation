"""Bounded optional motion generation via a private Kaggle GPU job."""
import base64
import io
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
import time
import hashlib

from PIL import Image

import editorial_profiles as profiles
import production_standards as standards

MAX_CLIPS = 3
MAX_SECONDS = 5
MAX_FRACTION = 0.20
MODEL = "Lightricks/LTX-Video"


def select_shots(edits, allowed_scenes):
    selected = {}
    last_motion_index = -2
    budget = sum(shot["duration_seconds"] for shot in edits) * MAX_FRACTION
    for index, shot in enumerate(edits):
        scene = shot["source_scene"]
        seconds = shot["duration_seconds"]
        if (scene in allowed_scenes and scene not in selected
                and shot.get("overlay_type", "none") == "none"
                and index >= last_motion_index + 2
                and seconds <= min(MAX_SECONDS, budget)):
            selected[scene] = index
            last_motion_index = index
            budget -= seconds
    return selected


def spread_scenes(scenes):
    """Keep chronological scene relevance while distributing motion across the edit."""
    scenes = sorted(scenes)
    if len(scenes) <= MAX_CLIPS:
        return scenes
    return [scenes[round(i * (len(scenes) - 1) / (MAX_CLIPS - 1))]
            for i in range(MAX_CLIPS)]


def generate(images, plan, scenes, destination, *, portrait=False):
    owner = os.getenv("KAGGLE_NOTEBOOK_OWNER", "")
    if not scenes or not re.fullmatch(r"[a-z0-9_]+", owner) or not os.getenv("KAGGLE_API_TOKEN"):
        print("Kaggle motion skipped: no eligible shots or missing Kaggle configuration", flush=True)
        return {}

    with TemporaryDirectory() as directory:
        work = Path(directory)
        jobs = []
        for scene in scenes:
            keyframe = images[scene] if portrait else standards.prepare_i2v_keyframe(images[scene], work / "keyframe.jpg")
            with Image.open(keyframe) as image:
                buffer = io.BytesIO()
                image.resize((288, 512) if portrait else (512, 288), Image.Resampling.LANCZOS).save(buffer, "JPEG", quality=82)
            prompt = ("" if portrait else standards.STYLE_BLOCK + " ") + plan[scene]["single_action"]
            jobs.append((scene, base64.b64encode(buffer.getvalue()).decode("ascii"), prompt))

        worker = Path(__file__).with_name("kaggle_motion_worker.py").read_text(encoding="utf-8")
        identity = hashlib.sha256(json.dumps([jobs, portrait, hashlib.sha256(worker.encode()).hexdigest()], sort_keys=True).encode()).hexdigest()[:20]
        slug = "documentary-motion-" + identity
        kernel = f"{owner}/{slug}"
        download_dir = destination / slug
        worker = Path(__file__).with_name("kaggle_motion_worker.py").read_text(encoding="utf-8")
        (work / "worker.py").write_text(worker + "\njobs = " + repr(jobs) + "\ngenerate(jobs, portrait=" + repr(portrait) + ")\n", encoding="utf-8")
        (work / "kernel-metadata.json").write_text(json.dumps({
            "id": kernel, "title": slug, "code_file": "worker.py",
            "language": "python", "kernel_type": "script", "is_private": True,
            "enable_gpu": True, "enable_internet": True,
        }), encoding="utf-8")
        limit = 7200 if portrait else 2700
        wait_limit = min(7800, max(limit + 300, int(os.getenv("KAGGLE_MOTION_WAIT_SECONDS", str(limit + 600)))))
        deadline = time.monotonic() + wait_limit

        cli_env = {key: os.environ[key] for key in ("PATH", "HOME", "KAGGLE_API_TOKEN")
                   if key in os.environ}
        cli_env["KAGGLE_CONFIG_DIR"] = str(work / "config")

        def run(*args):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Kaggle motion wait expired")
            return subprocess.run(
                ["kaggle", "kernels", *args], check=True, capture_output=True,
                text=True, timeout=min(remaining, 60), env=cli_env,
            ).stdout

        def safe_log(value):
            value = value.replace(os.environ["KAGGLE_API_TOKEN"], "[REDACTED]")
            value = re.sub(r"(?i)(https?://[^\s?]+)\?[^\s]+", r"\1?[REDACTED]", value)
            return "\n".join(line[:1500] for line in value.splitlines() if len(line) < 4000)[-16000:]

        def diagnostics():
            print("Kaggle notebook: https://www.kaggle.com/code/" + kernel, flush=True)
            try:
                logs = subprocess.run(["kaggle", "kernels", "logs", kernel],
                                      capture_output=True, text=True, timeout=60, env=cli_env)
                if logs.returncode == 0:
                    try:
                        records = json.loads(logs.stdout)
                        if isinstance(records, dict):
                            records = records.get("logs", [])
                        messages = [str(row.get("data", "")) for row in records if isinstance(row, dict)]
                    except (ValueError, TypeError):
                        messages = logs.stdout.splitlines()
                    # Huge traceback source lines contain embedded image data; omit them.
                    clean = [line for msg in messages for line in msg.splitlines()
                             if len(line) < 2000 and not re.fullmatch(r"[\s^~]+", line)]
                    important = [line for line in clean if re.search(
                        r"worker:|pip|error|failed|retry|network|connection|no matching|could not|traceback|exception|cuda|quota|denied",
                        line, re.I)]
                    print("Kaggle notebook diagnostic lines:\n" + safe_log("\n".join(important[-75:])), flush=True)
                    print("Kaggle notebook log tail:\n" + safe_log("\n".join(clean[-40:])), flush=True)
                else:
                    print("Notebook logs unavailable; open the notebook's Logs tab", flush=True)
            except (OSError, subprocess.SubprocessError):
                print("Notebook log retrieval timed out or is unsupported", flush=True)

        try:
            # Look up the stable request before pushing. Never duplicate an ambiguous submission.
            try:
                run("status", kernel)
            except subprocess.CalledProcessError as exc:
                details = (exc.stderr or "") + (exc.stdout or "")
                if not re.search(r"\b404\b|not found|does not exist", details, re.I):
                    # Kaggle sometimes reports a missing private slug as kernels.get denied.
                    # Only a successful owned-notebook listing can establish absence.
                    if not re.search(r"kernels\.get|permission.*denied",details,re.I):
                        raise
                    listing=run("list","--mine","--search",slug)
                    if slug in listing.lower():
                        raise
                run("push", "-p", str(work), "--accelerator", "NvidiaTeslaT4", "--timeout", str(limit))
            print("Kaggle notebook: https://www.kaggle.com/code/" + kernel, flush=True)
            last_status = None
            while True:
                response = run("status", kernel)
                status = response.strip().lower()
                if status != last_status:
                    print("Kaggle status: " + safe_log(response.strip()), flush=True)
                    last_status = status
                if re.search(r"\bcomplete(?:d)?\b", status):
                    break
                if re.search(r"\b(error|failed|cancelack|cancelled|canceled)\b", status):
                    raise RuntimeError("Kaggle GPU job failed")
                time.sleep(min(20, max(0, deadline - time.monotonic())))
            download_dir.mkdir(parents=True, exist_ok=True)
            run("output", kernel, "-p", str(download_dir), "--file-pattern", r"motion-[0-9]+\.mp4$")
        except subprocess.CalledProcessError as error:
            details = (error.stderr or "") + (error.stdout or "")
            if re.search(r"\b(401|403)\b", details):
                reason = "Kaggle authorization or notebook permissions"
            elif re.search(r"\b429\b|quota", details, re.IGNORECASE):
                reason = "Kaggle quota or rate limit"
            else:
                reason = "Kaggle CLI failure"
            print(f"{reason}; continuing with stills", flush=True)
            diagnostics()
            return {}
        except (OSError, subprocess.SubprocessError, RuntimeError) as error:
            print(f"Kaggle motion unavailable ({type(error).__name__}); continuing with stills", flush=True)
            diagnostics()
            return {}
    return {
        scene: path for scene in scenes
        if (path := download_dir / f"motion-{scene}.mp4").is_file()
    }


def render(source, target, seconds, cfg):
    width, height, fps = cfg["width"], cfg["height"], cfg["fps"]
    frames = round(seconds * fps)
    filters = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},fps={fps},setsar=1,format=yuv420p,"
        "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709"
    )
    command = ["ffmpeg", "-v", "error", "-y", "-i", str(source), "-map", "0:v:0",
               "-vf", filters, "-frames:v", str(frames)]
    command += profiles.export_video_args(fps, "delivery" if width >= 1920 else "draft")
    try:
        subprocess.run(command + ["-an", str(target)], check=True, timeout=60, capture_output=True)
        count = subprocess.check_output(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
             "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(target)],
            timeout=30, text=True,
        )
        if count.strip() == str(frames):
            return True
    except (OSError, subprocess.SubprocessError):
        pass
    target.unlink(missing_ok=True)
    return False
