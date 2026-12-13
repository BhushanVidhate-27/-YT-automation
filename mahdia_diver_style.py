"""Preview-only visual remake; exact reviewed voice from the previous Actions artifact."""
import hashlib
import io
import json
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image,ImageOps
from googleapiclient.http import MediaIoBaseDownload
from drive_handoff import drive_client
from gemini_fallback import generate_json
from reference_video import check_image, cloudflare_reference_image, compact_image, ken_burns, ImageGenerationNotConfigured

SOURCE=Path("source")
OUT=Path("remake")
REF_ID="1gNrpVF_TY0JR3k9XM0IBPtznLyzeJuQU"
REF_HASH="f774a7b5c8a259adae895ba1579d0f29e34434998a6a12b27906d7911b8fa8b9"

STYLE=("9:16 illustrated adventure documentary with cinematic 3D lighting and dimensional, tactile environments. "
       "When the guide is present: simple white circular stick-figure head, two flat black oval eyes, thick black outline, "
       "slim black stick limbs or a fitted black wetsuit, clear diving mask, yellow air tank, black gloves, and no visible "
       "human skin, hair, nose or beard. The figure is a stylized modern visual guide, not a historical portrait. "
       "No prehistoric people, cavemen, tunics, fur outfits, or realistic human faces. "
       "Underwater scenes use rich teal and navy, strong volumetric blue light, warm amber torch accents, marine silt, "
       "water caustics and textured pale marble. Surface scenes use warm sun, dark boat wood and vivid Mediterranean blue. "
       "Crisp subject silhouette, rich depth, bold closeups and legible action. References are for mascot and lighting only. "
       "Replace all depicted objects with this shot's actual Mahdia props. No captions, glyphs, logos, screenshots or UI.")
PLAN=[
("1907","A close low-angle shot of the modern white-circle mascot diver with clear mask, black wetsuit and yellow tank. "
 "An amber torch illuminates a single partially buried fluted white marble fragment through blue suspended silt.", True),
("40 METRES","Wide underwater shot down a rocky Tunisian seabed. Two small white-circle diver mascots with yellow tanks descend "
 "under blue sun rays, making the depth feel enormous. Large pale column sections are barely visible below.", True),
("80–70 BCE","Warm cinematic cutaway of an empty ancient wooden cargo vessel in Mediterranean water. "
 "Use wood grain, rope and a row of pale stone cargo under the wooden deck, no figures or human crew. No shipwreck storm.", False),
("THE CARGO","Object-only cutaway: a low, close view along warm wooden storage beams inside an illustrated cargo hold. "
 "A visible pale fluted column section fills the foreground, shaft grain and rope crisp, with blue sunlight through a hatch. No living figures.", False),
("MARBLE COLUMNS","An object-only museum-style underwater wide shot: three large white fluted stone shafts lie parallel "
 "on clean sand. Amber light from outside the frame illuminates the carved grooves. Blue water behind. No figure, no text.", False),
("SCULPTURES","Macro underwater still life of a single broken pale marble relief lying on sand. "
 "Show shallow carved ornament along the chipped edge. One warm beam rakes across the relief, "
 "with deep teal behind it. Tight framing. No faces, figures, letters or additional props.", False),
("EXCAVATION","Underwater over-the-shoulder shot: recognizable white-circle guide in black dive kit watches a taut rope with a "
 "simple lifting sling around a single marble shaft. Deep blue water, small bubbles, warm light on the heavy stone.", True),
("ARCHITECTURE AT SEA","Wide low-angle underwater tracking composition along aligned marble shafts and stone fragments, "
 "amber highlights fading into deep teal. A tiny white-circle diver mascot silhouette and torch at the far end. No standing temple.", True),
]

def run(*args):
    return subprocess.check_output(args,text=True,timeout=200)

def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def audio_hash(p):
    return run("ffmpeg","-v","error","-i",str(p),"-map","0:a:0","-c:a","copy","-f","hash","-hash","sha256","-").strip()

def times(path):
    def parse(x):
        h,m,s=map(int,x.replace(",",":").split(":")[:3])
        return ((h*60+m)*60+s)*1000+int(x.split(",")[-1])
    rows=[]
    for a,b in re.findall(r"(\d\d:\d\d:\d\d,\d{3}) --> (\d\d:\d\d:\d\d,\d{3})",path.read_text()):
        rows.append((round(parse(a)*24/1000),round(parse(b)*24/1000)))
    if len(rows)!=len(PLAN) or rows[0][0]!=0 or any(a>=b for a,b in rows) or any(x[1]!=y[0] for x,y in zip(rows,rows[1:])):
        raise ValueError("Approved captions do not define eight consecutive shots")
    return rows

def refs_from_original():
    original=OUT/"visual-reference.mp4"
    with original.open("wb") as f:
        reader=MediaIoBaseDownload(f,drive_client().files().get_media(fileId=REF_ID,supportsAllDrives=True))
        done=False
        while not done:
            _,done=reader.next_chunk()
    if digest(original)!=REF_HASH:
        raise ValueError("Visual reference file checksum mismatch")
    payload=[]
    for i,ts in enumerate((0.8,6.3,13.1)):
        frame=OUT/f"ref-{i}.jpg"
        run("ffmpeg","-v","error","-ss",str(ts),"-i",str(original),"-frames:v","1","-vf",
            "crop=iw:trunc(ih*0.64/2)*2:0:trunc(ih*0.14/2)*2,scale=480:-2","-y",str(frame))
        payload.append(compact_image(frame.read_bytes()))
    return payload

def assess(image,reference,shot,needs_mascot):
    prompt=("Review image 1 as a frame in an English archaeology documentary. Image 2 is only a style reference. "
            "Check recognizable same white circular-head black-line diver and textured cinematic lighting when required; "
            "if the shot is objects-only, reject a living figure. Strictly reject cave people, ancient humans in tunics, "
            "photorealistic human faces, unrelated objects, wrong main action, letters or UI. "
            "A visibly inanimate stone sculpture fragment is fine. JSON {pass:boolean,style_match:boolean,"
            "no_ancient_person:boolean,prop_and_action_correct:boolean,no_text_or_ui:boolean,issues:array}.")
    prompt+=(" Report only issues that fail one of the four required checks. If all four checks pass, set pass=true and issues=[]. "
             "For a marble relief shot, carved ornament can have any shape; the core requirement is a recognizably carved pale broken stone underwater.")
    verdict=generate_json(prompt,json.dumps({"shot":shot,"mascot_required":needs_mascot}),max_output_tokens=1200,
           reference_images=[compact_image(image.read_bytes()),reference])
    passed=all(verdict.get(k) is True for k in ("pass","style_match","no_ancient_person","prop_and_action_correct","no_text_or_ui")) and verdict.get("issues")==[]
    return passed, verdict

def timestamp(frames):
    cs=round(frames*100/24)
    return f"{cs//360000}:{(cs//6000)%60:02}:{(cs//100)%60:02}.{cs%100:02}"

def write_labels(slots, labels):
    header="""[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Top,DejaVu Sans,42,&H0000DFFF,&H0000DFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,8,32,32,145,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines=[]
    for (a,b), label in zip(slots,labels):
        lines.append(f"Dialogue: 0,{timestamp(a+4)},{timestamp(min(b-4,a+43))},Top,,0,0,0,,{label}")
    (OUT/"labels.ass").write_text(header+"\n".join(lines)+"\n",encoding="utf-8")

def main():
    OUT.mkdir(exist_ok=True)
    source=SOURCE/"short_en.mp4"
    review=json.loads((SOURCE/"manual_release_review.json").read_text())
    if review.get("passed") is not True or str(review.get("run_id"))!="49062229151" or digest(source)!=review.get("video_sha256"):
        raise ValueError("Wrong approved Mahdia source")
    caps=SOURCE/"captions_en.ass"
    slots=times(SOURCE/"captions_en.srt")
    refs=refs_from_original()
    evidence=[]
    checkpoint=OUT/"approved-shots"
    checkpoint.mkdir(exist_ok=True)
    saved_root=Path("checkpoint")
    loaded=json.loads((saved_root/"reviewed-scenes.json").read_text())
    expected={1,2,3,4,5,7,8}
    candidates={}
    for row in loaded:
        i=row.get("scene")
        if i not in expected or i in candidates:
            raise ValueError("Unexpected checkpoint scope")
        filename=saved_root/f"shot-{i}.jpg"
        if digest(filename)!=row["scene_hash"] or not all(row.get(k) is True for k in (
            "style_match","no_ancient_person","prop_and_action_correct","no_text_or_ui"
        )):
            raise ValueError("Checkpoint review or exact image hash failed")
        candidates[i]=(filename,row)
    if set(candidates)!=expected:
        raise ValueError("Expected seven exact approved frames; replace only scene six")
    clips=[]
    blocked=[]
    def save_checked(picture,row):
        evidence.append(row)
        (checkpoint/picture.name).write_bytes(picture.read_bytes())
        (checkpoint/"reviewed-scenes.json").write_text(json.dumps(evidence,indent=2))
    for i,((start,end),(label,shot,mascot)) in enumerate(zip(slots,PLAN),1):
        picture=OUT/f"shot-{i}.jpg"
        if i in candidates:
            previous,row=candidates[i]
            shutil.copyfile(previous,picture)
            save_checked(picture,row)
            print(f"Reused exact reviewed scene {i}/8",flush=True)
        else:
            feedback=""
            accepted=False
            for attempt in range(2):
                prior=[refs[0],refs[1 if i<5 else 2]]
                prompt=STYLE+" Scene (follow this scene, not the subject of a reference): "+shot
                if feedback:
                    prompt+=" Correct these earlier visual-review issues: "+feedback[:650]
                try:
                    raw=cloudflare_reference_image(prompt,[(x["mime_type"],x["data"]) for x in prior],"portrait")
                except ImageGenerationNotConfigured as error:
                    if "HTTP 400; 3030;" not in str(error):
                        raise
                    # Do not repeat a provider-blocked prompt. Keep working on the other scenes.
                    blocked.append((i,"provider did not return this shot"))
                    print(f"Scene {i}/8 provider hold; not retried",flush=True)
                    break
                check_image(raw)
                with Image.open(io.BytesIO(raw)) as im:
                    ImageOps.fit(im.convert("RGB"),(720,1280),method=Image.Resampling.LANCZOS).save(picture,quality=94)
                passed, verdict=assess(picture,refs[0],shot,mascot)
                if passed:
                    save_checked(picture,{"scene":i,"scene_hash":digest(picture),"attempts":attempt+1,
                        "style_match":True,"no_ancient_person":True,"prop_and_action_correct":True,"no_text_or_ui":True})
                    print(f"Scene {i}/8 passed visual checks",flush=True)
                    accepted=True
                    break
                raw_issues=verdict.get("issues")
                feedback="; ".join(str(x)[:140] for x in raw_issues[:4]) if isinstance(raw_issues,list) else "Fix style, mascot and required objects"
                fields=("style_match","no_ancient_person","prop_and_action_correct","no_text_or_ui")
                failed=[k for k in fields if verdict.get(k) is not True]
                print(f"Scene {i}/8 rejected on visual checks, attempt {attempt+1}: {failed or ['reviewer_hold']}",flush=True)
            else:
                blocked.append((i,"visual checks did not pass"))
            if not accepted:
                continue
        motion=OUT/f"motion-{i}.mp4"
        clip=OUT/f"clip-{i}.mp4"
        frames=end-start
        ken_burns(picture,motion,frames/24+.125,orientation="portrait",direction=1 if i%2 else -1)
        run("ffmpeg","-v","error","-y","-i",str(motion),"-frames:v",str(frames),"-an",
            "-vf","scale=720:1280,setsar=1,fps=24,format=yuv420p","-c:v","libx264","-preset","fast",str(clip))
        clips.append(clip)
    if blocked:
        raise ValueError("No final preview until each scene passes: "+str(blocked))
    concat=OUT/"concat.txt"
    concat.write_text("".join("file '"+x.name+"'\n" for x in clips))
    write_labels(slots,[label for label,_,_ in PLAN])
    final=OUT/"Mahdia-Diver-Style.mp4"
    run("ffmpeg","-v","error","-y","-f","concat","-safe","0","-i",str(concat),"-i",str(source),
        "-map","0:v:0","-map","1:a:0","-map_metadata","-1","-vf",f"ass={caps},ass={OUT/'labels.ass'},format=yuv420p",
        "-c:v","libx264","-preset","fast","-crf","18","-c:a","copy","-movflags","+faststart",str(final))
    run("ffmpeg","-v","error","-xerror","-i",str(final),"-f","null","-")
    if audio_hash(source)!=audio_hash(final):
        raise ValueError("Original audio stream changed")
    duration=float(run("ffprobe","-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",str(final)))
    if abs(duration-slots[-1][1]/24)>.12:
        raise ValueError("New visuals do not align with the original narration")
    (OUT/"review.json").write_text(json.dumps({"passed":True,"scene_checks":evidence,"unchanged_audio":True,
        "source_run":49062229151,"video_sha256":digest(final),"seconds":duration,"published":False},indent=2))
    print("Diver visual remake passed: eight approved shots; original audio stream unchanged; preview only",flush=True)

if __name__=="__main__":
    main()
