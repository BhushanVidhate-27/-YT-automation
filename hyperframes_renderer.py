"""Build and render HTML video compositions with HeyGen HyperFrames CLI.

No model-generated executable HTML/JS: only validated shot data and escaped text
enter a trusted template. Keep FFmpeg for narration muxing and validation.
"""
import html
import json
import os
import shutil
import subprocess
from pathlib import Path
import production_standards as standards
import editorial_profiles as profiles

VALID_CAMERAS = {"push_in", "pull_out", "pan_left", "pan_right", "hold", "detail"}


def composition_html(images, durations, edits, title="Historical Documentary", fps=None):
    cfg=standards.policy()
    fps=cfg["fps"] if fps is None else int(fps)
    width,height=cfg["width"],cfg["height"]
    if not (len(images) == len(durations) == len(edits)) or not images:
        raise ValueError("A positive duration, image and edit are required per scene")
    if any(float(t) <= 0 for t in durations):
        raise ValueError("Scene durations must be positive")
    total = sum(float(d) for d in durations)
    lines = [
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width,initial-scale=1'>",
        "<script src='https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js'></script>",
        "<style>",
        "*{box-sizing:border-box}html,body{padding:0;margin:0;background:#08141f;color:#f6ecd6}",
        "body{font-family:Georgia,serif;overflow:hidden}",
        "#stage{position:relative;width:%dpx;height:%dpx;overflow:hidden;background:#08141f}" % (width,height),
        ".scene{position:absolute;inset:0;overflow:hidden}",
        ".art{position:absolute;inset:-7%;width:114%;height:114%;object-fit:cover;transform-origin:center}",
        ".shade{position:absolute;inset:0;background:linear-gradient(0deg,rgba(4,14,23,.70),transparent 44%)}",
        ".tag{position:absolute;top:61%%;left:12%%;right:27%%;font-size:%dpx;padding:14px 18px;letter-spacing:.02em;" % max(24,round(height*.034)),
        "background:rgba(10,22,30,.84);border-radius:10px;color:#f2dbad;text-shadow:0 2px 8px #07131c}",
        ".rule{position:absolute;top:74%;left:12%;width:12%;height:3px;background:#c2a16c}",
        "@keyframes push_in{from{transform:scale(1)}to{transform:scale(1.105)}}",
        "@keyframes detail{from{transform:scale(1.24)}to{transform:scale(1.28)}}",
        "@keyframes pull_out{from{transform:scale(1.11)}to{transform:scale(1)}}",
        "@keyframes pan_left{from{transform:translateX(3%) scale(1.08)}to{transform:translateX(-3%) scale(1.08)}}",
        "@keyframes pan_right{from{transform:translateX(-3%) scale(1.08)}to{transform:translateX(3%) scale(1.08)}}",
        "</style></head><body>",
        "<div id='stage' class='clip' data-composition-id='documentary' data-width='%d' data-height='%d' data-fps='%d' data-duration='%.3f'>" % (width,height,fps,total),
    ]
    start = 0.0
    for i, (img, duration, edit) in enumerate(zip(images, durations, edits)):
        duration = float(duration)
        camera = edit.get("camera", "push_in")
        if camera not in VALID_CAMERAS:
            camera = "hold"
        motion = "" if camera == "hold" else "animation:%s %.3fs ease-in-out both;" % (camera,duration)
        label = html.escape(str(edit.get("overlay_text") or "")[:55])
        # The asset is copied into the composition's assets folder before rendering.
        fname = "assets/scene_%03d.jpg" % i
        lines.extend([
            "<section id='scene-%03d' class='scene clip' data-clip data-start='%.3f' data-duration='%.3f' " % (i+1,start,duration)
            + "style='z-index:%d'>" % (i+1),
            "<img class='art' src='%s' style='%s'>" % (fname,motion),
            "<div class='shade'></div>",
            ("<div class='tag'>%s</div><div class='rule'></div>" % label) if label else "",
            "</section>",
        ])
        start += duration
    lines.extend([
        "</div>",
        "<script>",
        "window.__timelines=window.__timelines||{};",
        "window.__timelines.documentary=gsap.timeline({paused:true});",
        "</script>",
        "</body></html>",
    ])
    return "\n".join(lines)


def build_project(images, durations, edits, destination, title):
    from PIL import Image
    folder = Path(destination)
    assets = folder / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    for index, source in enumerate(images):
        with Image.open(source) as picture:
            picture.convert("RGB").save(assets / ("scene_%03d.jpg" % index), quality=90)
    (folder / "index.html").write_text(
        composition_html(images, durations, edits, title=title), encoding="utf-8"
    )
    return folder


def render_hyperframes(images, durations, edits, narration_path, output_path, title,
                       project_directory):
    """Render locally with HyperFrames and mux independently generated narration."""
    if not shutil.which("npx"):
        raise RuntimeError("HyperFrames requires Node.js >=22 and npx")
    cfg=standards.policy()
    standards.validate_timeline(durations,edits)
    folder = build_project(images, durations, edits, project_directory, title)
    raw = folder / "visuals.mp4"
    # Use a trusted fixed command, never model supplied shell or CLI flags.
    subprocess.run(
        ["npx", "--yes", "hyperframes", "lint", str(folder)],
        check=True, timeout=150,
    )
    subprocess.run(
        ["npx", "--yes", "hyperframes", "render", str(folder),
         "--fps", str(cfg["fps"]), "--output", str(raw.resolve())],
        check=True, timeout=5400,
    )
    ffmpeg=["ffmpeg","-hide_banner","-loglevel","error","-y",
            "-i",str(raw),"-i",str(narration_path),
            "-map","0:v:0","-map","1:a:0",
            "-vf",("scale=%d:%d:flags=lanczos:in_range=auto:out_range=limited,"
                   "setsar=1,format=yuv420p,"
                   "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709")
                   % (cfg["width"],cfg["height"]),
            "-r",str(cfg["fps"])]
    ffmpeg+=profiles.export_video_args(
        cfg["fps"],"delivery" if cfg["width"]>=1920 else "draft")
    ffmpeg+=["-c:a","aac","-b:a","192k","-ar","48000","-ac","2",
             "-shortest","-movflags","+faststart",str(output_path)]
    subprocess.run(ffmpeg,check=True,timeout=5400)
    standards.validate_video(output_path,sum(durations),cfg)
    return Path(output_path)
