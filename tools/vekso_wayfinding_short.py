"""One original Short; reuse distinct relevant artwork from the matching long episode."""
import json
import math
import subprocess
from pathlib import Path
from reference_narrative_profile import TOPIC, SOURCES

BEATS = (
    ("No land in sight. Imagine steering a canoe anyway. Polynesian wayfinders could start looking for an island before it appeared on the horizon.", ("canoe", "horizon", "open ocean")),
    ("A steady ocean swell gave them a direction to hold, even when the wind stirred up smaller waves.", ("swell", "wave")),
    ("Some seabirds headed back toward land later in the day. Their flight offered a direction to check, not an exact distance.", ("seabird", "bird")),
    ("A patch of clouds could be another clue. But a cloud alone was no proof.", ("cloud",)),
    ("Swells helped hold a course. Birds and clouds helped narrow the search. When clues agreed, the empty horizon was no longer a blind guess.", ("island", "landfall", "reef")),
)

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def choose_images(root):
    plan = read(root / "scene_plan.json")
    candidates = {}
    for i, scene in enumerate(plan):
        path = (root / "scenes" / f"image_{i:03d}.jpg").resolve()
        meta = path.with_suffix(".source.json")
        if (path.is_file() and path.stat().st_size > 1000 and meta.is_file()
                and read(meta).get("kind") == "generated_illustration"):
            context = " ".join(str(scene.get(k, "")) for k in
                               ("subject", "single_action", "image_prompt")).casefold()
            candidates[i] = path, context
    chosen = {}
    for beat in (1, 2, 3, 0, 4):
        cues = BEATS[beat][1]
        slot = beat / (len(BEATS) - 1) * (len(plan) - 1)
        matches = sorted((i for i, (_, text) in candidates.items()
                          if i not in chosen.values() and any(c in text for c in cues)),
                         key=lambda i: (-sum(c in candidates[i][1] for c in cues), abs(i-slot)))
        if not matches:
            raise RuntimeError(f"No distinct matching original illustration for Short beat {beat+1}")
        chosen[beat] = matches[0]
    return [(chosen[i], candidates[chosen[i]][0]) for i in range(len(BEATS))]

def render():
    import captioning
    import documentary_v2 as doc
    from reference_video import ken_burns
    from PIL import Image, ImageFilter, ImageOps

    root = Path("output")
    if read(root / "render_report.json").get("topic") != TOPIC:
        raise RuntimeError("Unexpected episode; refusing mismatched visuals")
    images = choose_images(root)
    out = Path("short_preview").resolve()
    work = out / "work"
    work.mkdir(parents=True, exist_ok=True)
    doc.OUT, doc.WORK = out, work
    lines = [line for line, _ in BEATS]
    audio, durations = doc.audio(lines)
    length = sum(durations)
    if not 35 <= length <= 55:
        raise RuntimeError(f"Short narration duration outside 35–55 s: {length:.2f}")
    captions = captioning.save_srt(lines, durations, out / "captions_en.srt")
    captioning.validate_srt(captions, length)
    clips = []
    for i, ((_, path), seconds) in enumerate(zip(images, durations)):
        with Image.open(path) as original:
            source = original.convert("RGB")
            portrait = ImageOps.fit(source, (720, 1280)).filter(ImageFilter.GaussianBlur(28))
            portrait = Image.blend(portrait, Image.new("RGB", portrait.size), .4)
            fg = ImageOps.contain(source, (620, 720))
            portrait.paste(fg, ((720 - fg.width)//2, (1280 - fg.height)//2))
            frame = work / f"portrait_{i}.jpg"
            portrait.save(frame, quality=94)
        clip = work / f"beat_{i}.mp4"
        ken_burns(frame, clip, seconds, orientation="portrait", direction=1 if i%2==0 else -1)
        clips.append(f"file 'work/{clip.name}'")
    (out / "concat.txt").write_text("\n".join(clips)+"\n", encoding="utf-8")
    movie = out / "wayfinding_short_en.mp4"
    subprocess.run([
        "ffmpeg","-hide_banner","-loglevel","error","-y","-f","concat","-safe","1",
        "-i","concat.txt","-i",str(Path(audio).resolve()),"-map","0:v:0","-map","1:a:0",
        "-vf","subtitles=captions_en.srt:force_style='FontName=DejaVu Sans,FontSize=15,MarginL=15,MarginR=15,MarginV=47,Outline=2'",
        "-c:v","libx264","-preset","veryfast","-pix_fmt","yuv420p","-crf","20",
        "-c:a","aac","-b:a","128k","-movflags","+faststart","-shortest",movie.name,
    ], cwd=out, timeout=300, check=True)
    probe=json.loads(subprocess.check_output([
        "ffprobe","-v","error","-show_streams","-show_format","-of","json",str(movie)
    ],text=True,timeout=30))
    video=next(s for s in probe["streams"] if s["codec_type"]=="video")
    voice=next(s for s in probe["streams"] if s["codec_type"]=="audio")
    duration=float(probe["format"]["duration"])
    if (video["width"]*16!=video["height"]*9 or video["codec_name"]!="h264"
            or voice["codec_name"]!="aac" or not math.isfinite(duration)
            or not 35<=duration<=55 or abs(length-duration)>.35):
        raise RuntimeError("Short does not meet the portrait delivery contract")
    (out/"short_report.json").write_text(json.dumps({
        "title":"How Wayfinders Read an Ocean With No Land in Sight",
        "topic":TOPIC,"duration":duration,"narration":lines,"sources":SOURCES,
        "reused_scenes":[i for i,_ in images],"image_generation_calls":0,
        "captions_burned_in":True,"publish":False,"editorial_status":"PREVIEW",
    },ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"VEKSO_SHORT_PREVIEW_READY {duration:.2f}s")

if __name__ == "__main__":
    render()
