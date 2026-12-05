"""Native Studio thumbnail experiments. No YouTube writes or unofficial APIs."""
import argparse
from collections import Counter
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path
import re
import shutil
import tempfile
import unicodedata

from PIL import Image, ImageDraw, ImageEnhance, ImageFont, ImageOps, features

ANGLES = ("control", "evidence", "emotion")
GUIDE = {
    "control": "One unmistakable subject, simple iconic silhouette and graphic negative space, wide contextual framing",
    "evidence": "A single historically relevant tangible clue from the supplied story, macro detail and documentary framing, no imaginary artifacts",
    "emotion": "One expressive original stick-figure reacting to the central question, tighter portrait and cinematic contrast without exaggerated drama",
}
COLORS = {"control": "#FFE08A", "evidence": "#BDF2EE", "emotion": "#FFBEA7"}
JPG_LIMIT = 2_000_000
CHANNEL_ID = re.compile(r"UC[A-Za-z0-9_-]{22}\Z")
VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}\Z")
DIGEST = re.compile(r"[a-f0-9]{64}\Z")


def _check(condition, error):
    if not condition:
        raise ValueError(error)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _text(s, limit, label):
    _check(isinstance(s, str) and 0 < len(s.strip()) <= limit, f"Invalid {label}")
    _check(s == s.strip() and not any(unicodedata.category(c).startswith("C") for c in s),
           f"Unsafe {label}")
    return s


def validate_spec(spec):
    _check(isinstance(spec, dict) and set(spec) == {"channel_id", "lang", "title", "label", "art_brief", "comment"},
           "Expected exactly channel_id, lang, title, label, art_brief and comment")
    _check(isinstance(spec["channel_id"], str) and CHANNEL_ID.fullmatch(spec["channel_id"]),
           "Use the canonical UC channel ID")
    _check(spec["lang"] in ("hi", "en"), "Language must be hi or en")
    _text(spec["title"], 100, "fixed title")
    label = _text(spec["label"], 40, "thumbnail copy")
    _check(2 <= len(label.split()) <= 3 and any(c.isalpha() for c in label),
           "Thumbnail copy must be 2–3 words")
    _check((spec["lang"] == "hi") == bool(re.search(r"[\u0900-\u097f]", label)),
           "Hindi labels must include Devanagari; English labels must not")
    _text(spec["art_brief"], 400, "art brief")
    question = _text(spec["comment"], 300, "discussion question")
    _check(question.endswith("?"), "The suggested creator comment must be a question")


def prompts(spec):
    validate_spec(spec)
    return {
        style: f"Create NEW original art specifically for a horizontal YouTube thumbnail about: "
        f"{spec['title']}. Factual creative brief: {spec['art_brief']}. "
        f"{GUIDE[style]}. Relevant prehistoric stick-figure entertainment style where appropriate. "
        "Entire main subject stays in the right center even after a 16:9 center crop. "
        "Leave the left third dark and uncluttered for separately typeset copy. "
        "One strong focal point, readable on a phone. No text, letters, arrows, watermark or logo. "
        "No copied cover, misleading implication, or frame from a video."
        for style in ANGLES
    }


def _signature(im):
    vals = list(ImageOps.grayscale(im).resize((9, 8), Image.Resampling.LANCZOS).getdata())
    return tuple(vals[y * 9 + x] > vals[y * 9 + x + 1] for y in range(8) for x in range(8))


def _read_art(path):
    with Image.open(path) as original:
        _check(original.width >= 512 and original.height >= 320,
               f"Thumbnail artwork too small: {path.name}")
        _check(original.width * original.height <= 32_000_000, "Artwork too large")
        aspect = original.width / original.height
        _check(.74 <= aspect <= 2.7, f"Artwork is not suitable for a 16:9 crop: {path.name}")
        return ImageOps.exif_transpose(original).convert("RGB")


def _font(lang, size):
    f = "NotoSansDevanagari-Bold.ttf" if lang == "hi" else "NotoSans-Bold.ttf"
    return ImageFont.truetype("/usr/share/fonts/truetype/noto/" + f, size)


def render(im, destination, style, label, lang):
    _check(lang != "hi" or features.check_feature("raqm"), "Hindi text requires Pillow RAQM shaping")
    crop = ImageOps.fit(im, (1280, 720), method=Image.Resampling.LANCZOS).convert("RGBA")
    wash = Image.new("RGBA", crop.size)
    fade = ImageDraw.Draw(wash)
    for x in range(810):
        fade.line((x, 0, x, 719), fill=(13, 19, 33, int(225 * (1 - (x / 810) ** 1.4))))
    crop = Image.alpha_composite(crop, wash)
    draw = ImageDraw.Draw(crop)
    words = label.split()
    lines = [" ".join(words[:-1]), words[-1]]
    for size in range(120, 54, -2):
        font = _font(lang, size)
        if max(draw.textlength(s, font=font) for s in lines) <= 565:
            break
    else:
        raise ValueError("Text does not fit: shorten the 2–3 word label")
    for i, s in enumerate(lines):
        draw.text((66, 328 + i * (size + 18)), s, anchor="ls", font=font,
                  fill=COLORS[style], stroke_width=3, stroke_fill="#101827")
    if style == "evidence":
        draw.rounded_rectangle((66, 128, 154, 140), radius=6, fill=COLORS[style])
    elif style == "emotion":
        draw.rounded_rectangle((66, 531, 211, 543), radius=6, fill=COLORS[style])
    crop.convert("RGB").save(destination, format="JPEG", quality=93, optimize=True)
    _check(destination.stat().st_size < JPG_LIMIT, "Thumbnail exceeds 2 MB")


def _validate_manifest(pack):
    _check(isinstance(pack, dict) and set(pack) == {"version", "channel_id", "lang", "title", "experiment", "variants"},
           "Invalid experiment manifest schema")
    _check(pack["version"] == 1 and pack["experiment"] == "youtube-studio-thumbnail-only",
           "Only the native thumbnail-only experiment is supported")
    _check(isinstance(pack["channel_id"], str) and CHANNEL_ID.fullmatch(pack["channel_id"]), "Invalid channel ID")
    _check(pack["lang"] in ("hi", "en"), "Invalid language")
    _text(pack["title"], 100, "fixed title")
    vs = pack["variants"]
    _check(isinstance(vs, list) and len(vs) == 3 and all(isinstance(v, dict) for v in vs),
           "Exactly 3 manifest variants are required")
    for i, v in enumerate(vs):
        _check(set(v) == {"slot", "style", "file", "sha256", "art_sha256", "label"}
               and v["slot"] == "ABC"[i] and v["style"] in ANGLES and
               v["file"] == f"{v['slot']}-{v['style']}.jpg",
               "Variant slot, style or filename does not match the pack")
        _check(all(isinstance(v[k], str) and DIGEST.fullmatch(v[k]) for k in ("sha256", "art_sha256")),
               "Invalid image digest")
        _text(v["label"],40,"variant copy")
    _check(len({v["style"] for v in vs}) == len({v["sha256"] for v in vs}) ==
           len({v["art_sha256"] for v in vs}) == 3, "Pack variants must be unique")
    _check(len({v["label"] for v in vs}) == 1, "Keep thumbnail copy fixed for a design-angle test")


def validate_result(pack, result):
    _validate_manifest(pack)
    _check(isinstance(result, dict) and set(result) == {
        "source", "video_id", "channel_id", "lang", "scope", "title", "status", "winner", "watch_time_share", "variant_sha256"},
        "Invalid Studio report fields")
    _check(result["source"] == "youtube-studio" and result["scope"] == "thumbnail-only",
           "Only native Studio thumbnail-only results can be learned")
    for k in ("channel_id", "lang", "title"):
        _check(pack[k] == result[k], f"Studio report {k} does not match pack")
    _check(isinstance(result["video_id"], str) and VIDEO_ID.fullmatch(result["video_id"]), "Invalid video ID")
    _check(result["variant_sha256"] == {v["slot"]:v["sha256"] for v in pack["variants"]},
           "Results must identify the exact thumbnails and slot order")
    _check(result["status"] in ("winner", "performed_same", "inconclusive"),
           "Only completed YouTube reports can be logged; active/stopped tests are rejected")
    values = result["watch_time_share"]
    _check(isinstance(values, dict) and set(values) == set("ABC"), "Enter watch-time shares for all three slots")
    _check(all(type(n) in (int, float) and math.isfinite(n) and 0 <= n <= 100 for n in values.values())
           and abs(sum(values.values()) - 100) <= 2, "Invalid percentages; expected a total near 100")
    winner = result["winner"]
    if result["status"] == "winner":
        _check(winner in ("A", "B", "C") and all(values[winner] > values[k] for k in values if k != winner),
               "Studio-declared Winner must have the strictly highest watch-time share")
    else:
        _check(winner is None, "Non-winners may be logged but cannot train the recommender")


def load_ledger(path):
    _check(path.is_dir(), f"Ledger directory not found: {path}")
    rows = []
    for f in sorted(path.glob("*.json")):
        row = json.loads(f.read_text(encoding="utf-8"))
        _check(isinstance(row, dict) and set(row) == {"pack_id", "pack", "result"}, "Invalid ledger entry")
        _check(row["pack_id"] == _pack_id(row["pack"]), "Ledger manifest digest mismatch")
        validate_result(row["pack"], row["result"])
        rows.append(row)
    seen = set()
    packs = set()
    for row in rows:
        r = row["result"]
        _check(r["video_id"] not in seen and row["pack_id"] not in packs, "Duplicate Studio experiment in ledger")
        seen.add(r["video_id"])
        packs.add(row["pack_id"])
    return rows


def _pack_id(pack):
    return _sha(json.dumps(pack, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode())


def recommend(rows, channel_id, lang):
    wins = Counter()
    for row in rows:
        r = row["result"]
        if (r["channel_id"],r["lang"],r["status"]) == (channel_id, lang, "winner"):
            wins[next(v["style"] for v in row["pack"]["variants"] if v["slot"] == r["winner"])] += 1
    ranking = sorted(ANGLES,key=lambda x: (-wins[x], ANGLES.index(x)))
    lead, second = ranking[:2]
    picked = lead if wins[lead] >= 2 and wins[lead] > wins[second] else "control"
    return {"primary":picked, "explore":[a for a in ANGLES if a != picked],
            "official_wins":{a:wins[a] for a in ANGLES},
            "basis":"YouTube-declared winners from distinct videos only; no transfer across channels or languages"}


def pack(spec, target, ledger, *, art_dir=None, generator=None):
    _check((art_dir is None) != (generator is None), "Provide exactly one thumbnail artwork source")
    brief = prompts(spec)
    rows = load_ledger(ledger)
    choice = recommend(rows, spec["channel_id"], spec["lang"])
    order = [choice["primary"], *choice["explore"]]
    _check(not target.exists(), f"Pack already exists: {target}")
    art = {}
    for j, style in enumerate(ANGLES):
        source = generator(brief[style], j) if generator else art_dir / f"{style}.jpg"
        _check(source is not None, f"Thumbnail generator did not return {style} artwork")
        source = Path(source)
        art[style] = (_read_art(source), _sha(source.read_bytes()))
    for a, b in combinations(ANGLES, 2):
        x, y = _signature(art[a][0]), _signature(art[b][0])
        _check(art[a][1] != art[b][1] and sum(p != q for p, q in zip(x, y)) >= 6,
               f"{a} and {b} are too similar; provide genuinely distinct artwork")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as td:
        folder = Path(td) / "pack"
        folder.mkdir()
        pack_obj = {k:spec[k] for k in ("channel_id","lang","title")}
        pack_obj.update(version=1, experiment="youtube-studio-thumbnail-only", variants=[])
        for i, style in enumerate(order):
            slot = "ABC"[i]
            f = folder / f"{slot}-{style}.jpg"
            image, source_sha = art[style]
            render(image, f, style, spec["label"], spec["lang"])
            pack_obj["variants"].append(dict(slot=slot, style=style,file=f.name,sha256=_sha(f.read_bytes()),
                                            art_sha256=source_sha,label=spec["label"]))
        _validate_manifest(pack_obj)
        write(folder/"manifest.json",pack_obj)
        write(folder/"recommendation.json",choice)
        template={k:pack_obj[k] for k in ("channel_id","lang","title")}
        template.update(source="youtube-studio", scope="thumbnail-only", video_id="", status="",
                        winner=None, watch_time_share={k:None for k in "ABC"},
                        variant_sha256={v["slot"]:v["sha256"] for v in pack_obj["variants"]})
        write(folder/"result-template.json", template)
        (folder/"STUDIO.txt").write_text(
            "Desktop YouTube Studio > Content > this eligible long video > A/B Testing > Thumbnail only.\n"
            + "Keep the current video title fixed throughout. Upload in exactly this order:\n"
            + "".join(v["file"]+"\n" for v in pack_obj["variants"])
            + "\nUse Analytics > Reach > Manage test to read the final watch-time shares and outcome.\n"
            + "Suggested creator comment (optional; author posts it in Studio/YouTube):\n"
            + spec["comment"] + "\n"
            + "Optional hide like count: Video details > Show more > uncheck 'Show how many viewers like this video'.\n"
            + "These files do not publish the video, start the test, change likes, or post the comment.\n",
            encoding="utf-8")
        shutil.move(str(folder), str(target))
    return pack_obj


def record(manifest_path, result_path, ledger, output):
    obj = json.loads(manifest_path.read_text(encoding="utf-8"))
    result = json.loads(result_path.read_text(encoding="utf-8"))
    validate_result(obj,result)
    for v in obj["variants"]:
        f = manifest_path.parent / v["file"]
        _check(f.is_file() and _sha(f.read_bytes()) == v["sha256"], "An uploaded image does not match the manifest")
    rows = load_ledger(ledger)
    pack_id = _pack_id(obj)
    _check(not any(x["pack_id"] == pack_id or x["result"]["video_id"] == result["video_id"] for x in rows),
           "This pack or video is already logged")
    row = dict(pack_id=pack_id, pack=obj, result=result)
    _check(not output.exists(), "The result destination already exists; refusing to overwrite")
    output.mkdir(parents=True)
    write(output / (pack_id + ".json"), row)
    write(output / "recommendation.json", recommend([*rows,row], result["channel_id"],result["lang"]))


def read_json(p):
    return json.loads(p.read_text(encoding="utf-8"))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ledger",type=Path,default=Path("feedback/long-thumbnails"))
    action=p.add_subparsers(required=True,dest="action")
    b=action.add_parser("pack")
    for name in ("spec","art-dir","out"):
        b.add_argument("--"+name,type=Path,required=True)
    l=action.add_parser("record")
    for name in ("manifest","result","out"):
        l.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args()
    if a.action=="pack":
        pack(read_json(a.spec),a.out,a.ledger,art_dir=a.art_dir)
    else:
        record(a.manifest,a.result,a.ledger,a.out)
