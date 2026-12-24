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
from uuid import uuid4

import requests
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


def _azure_generate(images, plan, scenes, destination, *, portrait=False):
    endpoint=os.environ.get("AZURE_VM_VIDEO_ENDPOINT","").strip()
    if not endpoint:
        return None
    destination.mkdir(parents=True, exist_ok=True)
    headers={"Content-Type":"application/json"}
    api_key=os.environ.get("AZURE_VM_API_KEY","").strip()
    if api_key:
        headers["Authorization"]="Bearer "+api_key
    timeout=float(os.environ.get("AZURE_VM_TIMEOUT","300"))
    model=os.environ.get("AZURE_VM_VIDEO_MODEL","")
    out={}
    for scene in scenes:
        prompt=(("" if portrait else standards.STYLE_BLOCK + " ") + plan[scene].get("single_action","")).strip()
        payload={"prompt":prompt[:4000],"model":model,"seconds":min(MAX_SECONDS,5),"portrait":portrait}
        try:
            with Image.open(images[scene]) as im:
                buf=io.BytesIO(); im.convert("RGB").save(buf,format="JPEG",quality=92)
            payload["image"]=base64.b64encode(buf.getvalue()).decode("ascii")
        except Exception:
            pass
        try:
            r=requests.post(endpoint,headers=headers,json=payload,timeout=timeout)
            r.raise_for_status()
            target=destination/f"motion-{scene}.mp4"
            if r.headers.get("content-type","",).startswith("video/") or r.headers.get("content-type","").startswith("application/octet-stream"):
                target.write_bytes(r.content)
            else:
                obj=r.json()
                encoded=obj.get("video") or obj.get("b64_json") or (obj.get("data") or [{}])[0].get("b64_json")
                if not encoded:
                    raise ValueError("No video in Azure response")
                target.write_bytes(base64.b64decode(encoded))
            if target.is_file() and target.stat().st_size>1000:
                out[scene]=target
        except Exception as error:
            print(f"Azure motion unavailable for scene {scene} ({type(error).__name__}); continuing", flush=True)
    return out


def generate(images, plan, scenes, destination, *, portrait=False):
    azure=_azure_generate(images, plan, scenes, destination, portrait=portrait)
    if azure is not None:
        if azure:
            print(f"Azure VM motion generated {len(azure)} clip(s)", flush=True)
        else:
            print("Azure VM motion endpoint configured but produced no clips; continuing with stills", flush=True)
        return azure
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

        slug = "documentary-motion-" + uuid4().hex[:16]
        kernel = f"{owner}/{slug}"
        download_dir = destination / slug
        worker = Path(__file__).with_name("kaggle_motion_worker.py").read_text(encoding="utf-8")
        (work / "worker.py").write_text(worker + "\ngenerate(" + repr(jobs) + ", portrait=" + repr(portrait) + ")\n", encoding="utf-8")
        (work / "kernel-metadata.json").write_text(json.dumps({
            "id": kernel, "title": slug, "code_file": "worker.py",
            "language": "python", "kernel_type": "script", "is_private": True,
            "enable_gpu": True, "enable_internet": True,
        }), encoding="utf-8")
        limit = 7200 if portrait else 1200
        # An isolated preview may lower the existing limit, never increase it.
        configured = os.getenv("KAGGLE_MOTION_LIMIT_SECONDS", "")
        if configured:
            if not configured.isdecimal() or int(configured) < 60:
                raise ValueError("Invalid Kaggle motion time budget")
            limit = min(limit, int(configured))
        deadline = time.monotonic() + limit

        cli_env = {key: os.environ[key] for key in ("PATH", "HOME", "KAGGLE_API_TOKEN")
                   if key in os.environ}
        (work / "config").mkdir(exist_ok=True)
        cli_env["KAGGLE_CONFIG_DIR"] = str(work / "config")

        def run(*args):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Kaggle motion wait expired")
            return subprocess.run(
                ["kaggle", "kernels", *args], check=True, capture_output=True,
                text=True, timeout=min(remaining, 60), env=cli_env,
            ).stdout

        try:
            # Push only once, since an ambiguous network error may already have queued the job.
            run("push", "-p", str(work), "--accelerator", "NvidiaTeslaT4", "--timeout", str(limit))
            while True:
                status = run("status", kernel).partition("\n")[0].lower()
                if re.search(r"\bcomplete\b", status):
                    break
                if re.search(r"\b(error|cancelack|cancelled|canceled)\b", status):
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
            elif "ModuleNotFoundError" in details and re.search(r"\bsix\b", details):
                reason = "Kaggle CLI missing declared runtime dependency six"
            elif "unrecognized arguments" in details.lower():
                reason = "Kaggle CLI argument mismatch"
            else:
                reason = f"Kaggle CLI failure (exit {error.returncode})"
            print(f"{reason}; continuing with stills", flush=True)
            return {}
        except (OSError, subprocess.SubprocessError, RuntimeError) as error:
            print(f"Kaggle motion unavailable ({type(error).__name__}); continuing with stills", flush=True)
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
