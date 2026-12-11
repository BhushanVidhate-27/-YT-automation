"""Private Uruk editorial review: original illustrations and the accepted English voice."""
import base64
import hashlib
import io
import json
import math
from pathlib import Path
import random
import subprocess
import textwrap
import wave

from PIL import Image, ImageDraw, ImageFont
from uruk_narration_revision import AFTER, CATALOG_ID, RUN_ID

ROOT = Path("short_output")
OUT = Path("uruk-editorial-review")
W,H=720,1280
INK=(24,31,34)
PAPER=(228,203,154)
MUTED=(172,164,138)
TERRA=(191,111,71)
DARK=(100,67,54)
TEAL=(65,147,139)
LIGHT=(245,232,202)
LABELS=[("THE CITY","URUK"),("THE SETTING","RIVER PLAIN"),("THE CHANGE","DENSER STREETS"),
        ("THE WORK","FARMS + CRAFTS"),("THE RECORD","CLAY ACCOUNTS"),
        ("THE BUILDINGS","MUD BRICK"),("THE TRADE-OFF","CROWDED SPACE"),("THE LEGACY","CITY LIFE")]
SOURCES=[
 "https://www.metmuseum.org/essays/uruk-the-first-city",
 "https://www.metmuseum.org/essays/art-of-the-first-cities-in-the-third-millennium-b-c",
 "https://www.metmuseum.org/art/collection/search/327384",
]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def verified_voice():
    identity=json.loads((ROOT/"stage_identity.json").read_text())
    brief=json.loads((ROOT/"short_brief.json").read_text())
    beats=json.loads((ROOT/"script_en.json").read_text())["beats"]
    rec=json.loads((ROOT/"stage_checkpoints.json").read_text())["voice-en"]
    if (str(identity.get("run_id"))!=RUN_ID or brief.get("catalog_id")!=CATALOG_ID
            or [b["narration"] for b in beats]!=AFTER["en"]
            or str(rec.get("run_id"))!=RUN_ID or rec.get("status")!="complete"):
        raise ValueError("Original accepted English narration checkpoint required")
    paths=[]
    for i in range(8):
        p=ROOT/f"en_{i}.wav"
        if rec["files"].get(p.as_posix())!=digest(p):
            raise ValueError("Voice file no longer matches the accepted checkpoint")
        with wave.open(str(p),"rb") as voice:
            seconds=voice.getnframes()/voice.getframerate()
        if not 0.8 < seconds <= 5.0:
            raise ValueError("Voice outside the protected five-second window")
        paths.append(p)
    return paths


def font(size,bold=False):
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans"+("-Bold" if bold else "")+".ttf",size)


def draw_card(i):
    rng=random.Random(132+i)
    im=Image.new("RGB",(W,H),INK)
    d=ImageDraw.Draw(im)
    for y in range(225,954):
        shade=27+(y-225)//55
        d.line((0,y,W,y), fill=(shade,shade+8,shade+7))
    for _ in range(1800):
        x,y=rng.randrange(W),rng.randrange(230,945)
        d.point((x,y),fill=rng.choice(((40,51,48),(55,55,43),(39,51,50))))
    d.text((55,60),f"MESOPOTAMIA    /    {i+1:02} OF 08",font=font(21,True),fill=MUTED)
    d.text((55,126),LABELS[i][1],font=font(48,True),fill=LIGHT)
    d.line((55,202,665,202),fill=TERRA,width=4)
    d.text((55,249),LABELS[i][0],font=font(19,True),fill=PAPER)
    d.line((55,908,665,908),fill=TERRA,width=3)
    d.text((55,925),"ORIGINAL EDITORIAL ILLUSTRATION  •  NOT A RECONSTRUCTION",font=font(14,True),fill=MUTED)

    def house(x,y,k=1):
        d.polygon([(x,y),(x+75*k,y-32*k),(x+133*k,y),(x+58*k,y+34*k)],fill=PAPER,outline=DARK,width=2)
        d.polygon([(x,y),(x+58*k,y+34*k),(x+58*k,y+81*k),(x,y+47*k)],fill=TERRA)
        d.polygon([(x+58*k,y+34*k),(x+133*k,y),(x+133*k,y+47*k),(x+58*k,y+81*k)],fill=DARK)
        d.line((x+95*k,y+25*k,x+95*k,y+58*k),fill=PAPER,width=max(1,int(3*k)))

    if i in (0,2,6,7):
        density={0:4,2:6,6:7,7:5}[i]
        for row in range(density):
            for col in range(4):
                if (row+col+i)%6==0: continue
                house(90+col*130+(row%2)*20,370+row*67+(col%2)*16,0.70+i*0.012)
        if i==6:
            d.line((345,372,345,826),fill=TEAL,width=4)
            d.rounded_rectangle((192,808,505,861),14,fill=INK,outline=TEAL,width=2)
            d.text((217,821),"SHARED ROUTE",font=font(22,True),fill=LIGHT)
        if i==7:
            for j,label in enumerate(("TRADE","RECORDS","WORK")):
                x=90+j*192
                d.rounded_rectangle((x,780,x+170,846),16,outline=TEAL,width=3)
                d.text((x+12,801),label,font=font(19,True),fill=LIGHT)
    elif i==1:
        for j,k in enumerate((205,484)):
            pts=[(k+int(36*math.sin(v/88+j)),v) for v in range(338,844,4)]
            d.line(pts,fill=TEAL,width=23)
            d.line(pts,fill=(133,194,173),width=5)
        d.ellipse((335,678,372,715),fill=TERRA,outline=LIGHT,width=3)
        d.text((380,680),"URUK",font=font(28,True),fill=LIGHT)
        d.rounded_rectangle((70,832,515,882),14,fill=INK,outline=TEAL,width=2)
        d.text((91,842),"TIGRIS + EUPHRATES BASIN",font=font(23,True),fill=PAPER)
    elif i==3:
        for j in range(6):
            x=125+j*41
            d.line((x,684,x+18,456+j*12),fill=PAPER,width=5)
            for k in range(5):
                y=514+k*24
                d.ellipse((x-5,y,x+26,y+12),fill=TERRA)
        d.ellipse((383,476,615,523),fill=PAPER)
        d.polygon([(384,500),(413,669),(462,743),(542,743),(584,669),(615,500)],fill=TERRA,outline=PAPER,width=4)
        for y in range(540,715,34):
            d.arc((416,y-28,583,y+30),0,180,fill=DARK,width=5)
        d.text((112,796),"GRAIN",font=font(25,True),fill=LIGHT)
        d.text((432,796),"POTTERY",font=font(25,True),fill=LIGHT)
    elif i==4:
        d.rounded_rectangle((136,356,587,787),85,fill=DARK)
        d.rounded_rectangle((120,339,573,766),85,fill=TERRA,outline=PAPER,width=6)
        for j in range(4):
            for k in range(4):
                x=181+87*k
                y=420+78*j
                d.polygon([(x,y),(x+29,y+5),(x+14,y+30)],fill=DARK)
                d.line((x+36,y+16,x+57,y+23),fill=DARK,width=5)
        d.text((150,821),"SCHEMATIC MARKS, NOT A TRANSCRIPTION",font=font(18,True),fill=PAPER)
    elif i==5:
        # An elevated platform and single building, not a reconstructed temple.
        house(75,654,3.6)
        house(220,555,1.8)
        d.rounded_rectangle((135,817,625,875),14,fill=INK,outline=TEAL,width=2)
        d.text((162,832),"BUILDING ON AN ELEVATED PLATFORM",font=font(21,True),fill=PAPER)

    cap=textwrap.wrap(AFTER["en"][i],width=36)
    if len(cap)>3: raise ValueError("Caption overflow")
    for j,row in enumerate(cap):
        d.text((360,993+j*40),row,anchor="mt",font=font(28,True),fill=LIGHT)
    return im


def main():
    voices=verified_voice()
    OUT.mkdir(exist_ok=True)
    sheet=Image.new("RGB",(960,854))
    segments=[]
    for i,voice in enumerate(voices):
        card=draw_card(i)
        card.save(OUT/f"uruk_card_{i}.png")
        sheet.paste(card.resize((240,427),Image.Resampling.LANCZOS),(i%4*240,i//4*427))
        dest=OUT/f"clip_{i}.mp4"
        subprocess.run(["ffmpeg","-v","error","-y","-loop","1","-framerate","24",
            "-i",str(OUT/f"uruk_card_{i}.png"),"-i",str(voice),"-t","5",
            "-af","apad","-vf","fade=t=in:st=0:d=0.10,format=yuv420p",
            "-c:v","libx264","-preset","fast","-crf","20","-c:a","aac","-ar","48000","-ac","1",str(dest)],check=True)
        segments.append(dest.name)
    listfile=OUT/"clips.txt"
    listfile.write_text("".join("file '"+name+"'\n" for name in segments))
    video=OUT/"uruk_english_review.mp4"
    subprocess.run(["ffmpeg","-v","error","-y","-f","concat","-safe","1","-i",str(listfile),
                    "-c","copy","-movflags","+faststart",str(video)],check=True)
    duration=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration",
        "-of","default=noprint_wrappers=1:nokey=1",str(video)]).strip())
    if abs(duration-40)>0.25: raise ValueError("English cut is not 40 seconds")
    b=io.BytesIO();sheet.save(b,format="JPEG",quality=63,optimize=True)
    print("URUK_CARD_REVIEW",base64.b64encode(b.getvalue()).decode(),flush=True)
    report={"episode":RUN_ID,"catalog":CATALOG_ID,"language":"en","publish":False,
            "sources":SOURCES,"visuals":{"original_editorial_illustrations":8,"generated_reference_images":0},
            "audio_sha256":[digest(p) for p in voices],"video_sha256":digest(video),"duration":duration}
    (OUT/"uruk_review.json").write_text(json.dumps(report,sort_keys=True))
    print("URUK_PRIVATE_REVIEW",json.dumps(report),flush=True)


if __name__=="__main__":
    main()
