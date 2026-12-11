"""Create an open-captioned delivery derivative without changing either reviewed cut."""
import base64
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import textwrap
from PIL import Image

ROOT = Path("review")
OUT = Path("caption-review")
HASH = {
    "en": "1fa74ec7861a41f40aa77f3d008b154d44592a15353997e6b046331c172fb765",
    "hi": "8e98ea1ef06c773b170a439151a7afb5e1521eddc75efb5a5050855fe7c78559",
}
RUNTIME = {"en":181.000,"hi":243.600}
TIME = r"(\d{2}):(\d{2}):(\d{2}),(\d{3})"
HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1280
PlayResY: 720
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Noto Sans,30,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,2,0,2,65,65,12,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def one(name):
    matches = list(ROOT.rglob(name))
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous approved input " + name)
    return matches[0]


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def cues(path, lang):
    previous = -1
    parsed = []
    for block in re.split(r"\n\s*\n", path.read_text(encoding="utf-8-sig").strip()):
        lines = block.splitlines()
        if len(lines) < 3 or not lines[0].strip().isdigit():
            raise ValueError("Invalid caption block")
        bounds = re.fullmatch(TIME + r"\s*-->\s*" + TIME, lines[1].strip())
        if not bounds:
            raise ValueError("Invalid caption bounds")
        times = []
        for offset in (0, 4):
            hours, minutes, seconds, millis = map(int, bounds.groups()[offset:offset+4])
            ms = (hours*3600+minutes*60+seconds)*1000+millis
            times.append((ms, f"{hours}:{minutes:02}:{seconds:02}.{millis//10:02}"))
        if not previous <= times[0][0] < times[1][0] <= RUNTIME[lang]*1000+50:
            raise ValueError("Caption time is outside the approved cut")
        previous = times[1][0]
        raw = " ".join(notice.strip() for notice in lines[2:])
        if not raw or any(x in raw for x in ("{", "}", chr(92), "<", ">")):
            raise ValueError("Unsafe caption text")
        rows = textwrap.wrap(raw, width=64 if lang=="en" else 73,
                             break_long_words=False, break_on_hyphens=False)
        if not rows or len(rows)>2:
            raise ValueError("Caption is too long for reserved space")
        parsed.append((times, rows))
    if len(parsed)<15:
        raise ValueError("Caption track unexpectedly short")
    return parsed


def media(path):
    return json.loads(subprocess.check_output(["ffprobe","-v","error","-show_entries",
        "format=duration:stream=codec_name,codec_type,width,height,avg_frame_rate",
        "-of","json",str(path)]))


def sample(movie, rows, lang):
    canvas = Image.new("RGB", (1280, 720))
    n = len(rows)
    for i,index in enumerate((n//7, 3*n//7, 5*n//7, 6*n//7)):
        bounds = rows[index][0]
        at = (bounds[0][0]+bounds[1][0])/2000
        data = subprocess.check_output(["ffmpeg","-v","error","-ss",str(at),"-i",str(movie),
            "-frames:v","1","-vf","scale=640:360","-f","image2pipe","-vcodec","mjpeg","-threads","1","-"])
        canvas.paste(Image.open(io.BytesIO(data)).convert("RGB"),((i%2)*640,(i//2)*360))
    buf=io.BytesIO()
    canvas.save(buf,format="JPEG",quality=65,optimize=True)
    print("CAPTION_SAMPLE",lang,base64.b64encode(buf.getvalue()).decode(),flush=True)


def main():
    OUT.mkdir(exist_ok=True)
    report = {}
    for lang, approved in HASH.items():
        source = one(f"documentary_{lang}.mp4")
        if digest(source)!=approved:
            raise ValueError("The source is not the exact reviewed cut")
        srt = one(f"captions_{lang}.srt")
        rows = cues(srt,lang)
        ass = OUT / f"captions_{lang}.ass"
        font = "Noto Sans" if lang=="en" else "Noto Sans Devanagari"
        header = HEADER.replace("Default,Noto Sans,",f"Default,{font},")
        body = "\n".join(f"Dialogue: 0,{tm[0][1]},{tm[1][1]},Default,,0,0,0,," +
                         (chr(92)+"N").join(words) for tm, words in rows)
        ass.write_text(header + body + "\n", encoding="utf-8")
        out=OUT/f"dholavira_open_captions_{lang}.mp4"
        subprocess.run(["ffmpeg","-v","error","-nostdin","-y","-i",str(source),
            "-map","0:v:0","-map","0:a:0","-vf",f"scale=1120:630,pad=1280:720:80:0:black,ass={ass}",
            "-c:v","libx264","-preset","fast","-crf","19","-pix_fmt","yuv420p","-c:a","copy",
            "-movflags","+faststart",str(out)],check=True)
        info=media(out)
        video=[s for s in info["streams"] if s["codec_type"]=="video"]
        audio=[s for s in info["streams"] if s["codec_type"]=="audio"]
        if (len(video)!=1 or len(audio)!=1 or video[0]["codec_name"]!="h264" or audio[0]["codec_name"]!="aac"
                or (video[0]["width"],video[0]["height"])!=(1280,720)
                or abs(float(info["format"]["duration"])-RUNTIME[lang])>0.08):
            raise ValueError("Caption derivative duration or streams changed unexpectedly")
        report[lang]={"source_sha256":approved,"derivative_sha256":digest(out),
            "captions_sha256":digest(srt),"caption_count":len(rows),"runtime":info["format"]["duration"]}
        sample(out,rows,lang)
    (OUT/"derivative.json").write_text(json.dumps(report,sort_keys=True),encoding="utf-8")
    print("CAPTION_DERIVATIVES",json.dumps(report,sort_keys=True),flush=True)


if __name__=="__main__":
    main()
