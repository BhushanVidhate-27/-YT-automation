"""Offline V1 recovery audit. No model, network, Drive write, or YouTube call.

Uses prior run's real narration and accepted images. The absent eighth scene is
represented by a conspicuous synthetic test fixture solely to exercise editing.
Never creates a production manifest or public upload, even on success.
"""
import hashlib
import json
from pathlib import Path
from shutil import copyfile
import tempfile
from PIL import Image,ImageDraw
import shorts_bilingual as b
import shorts_stages as stages
from reference_video import ken_burns,check_image,write_json
from shorts_production import verify_final
from captioning import validate_srt

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def main():
    source=Path("audit_recovery")
    original=read(source/"stage_identity.json")["run_id"]
    if original!="46030919687":raise ValueError("Unexpected original episode")
    scripts={lang:read(source/f"script_{lang}.json") for lang in ("hi","en")}
    timeline={lang:read(source/f"timeline_{lang}.json") for lang in ("hi","en")}
    brief=read(source/"short_brief.json")
    from cartoon_fiction import validate_lock
    validate_lock(brief,scripts)
    plan=read(source/"scene_prompts.json")
    if len(plan["shots"])!=8 or any(row["scene_id"]!=i or row["narration"]!=scripts["en"]["beats"][i]["narration"] for i,row in enumerate(plan["shots"])):
        raise ValueError("Saved storyboard does not match locked script")
    anchor=source/"character_anchor.png"
    check_image(anchor.read_bytes())
    accepted=[source/f"scene_{i:03d}.jpg" for i in range(7)]
    for pic in accepted:check_image(pic.read_bytes())
    if (source/"scene_007.jpg").exists():raise ValueError("Expected missing final scene")
    print("Verified saved script, original anchor, seven recovered illustrations and bilingual timing",flush=True)
    with tempfile.TemporaryDirectory(prefix="v1_audit_") as folder:
        out=Path(folder)
        b.OUT=out
        stages.OUT=out
        # This is deliberately not a complete episode; a bright nonpublishable
        # test pattern exercises the missing shot's timing without another API call.
        fixture=out/"test_fixture.jpg"
        im=Image.new("RGB",(720,1280),"#ead7b0")
        d=ImageDraw.Draw(im)
        for x in range(0,720,80):
            d.rectangle((x,100,x+40,1170),fill="#3c5665")
        d.rectangle((40,480,680,680),fill="#ffffff")
        d.text((130,550),"AUDIT FIXTURE ONLY - NOT FOR PUBLICATION",fill="black")
        im.save(fixture,quality=92)
        shots=accepted+[fixture]
        for lang in ("hi","en"):
            if len(timeline[lang])!=8:raise ValueError("Expected eight narration beats")
            paths={}
            for i,(pic,seconds) in enumerate(zip(shots,timeline[lang])):
                copyfile(source/f"{lang}_{i}.wav",out/f"{lang}_{i}.wav")
                clip=out/f"audit_motion_{lang}_{i}.mp4"
                ken_burns(pic,clip,float(seconds)+.15,direction=1 if i%2==0 else -1)
                b.motion_check(clip)
                paths[str(i)]=str(clip)
            write_json(out/f"motion_paths_{lang}.json",paths)
        b.edit_stage(scripts,timeline)
        b.quality_stage(timeline)
        for lang in ("hi","en"):
            verify_final(out/f"short_{lang}.mp4",sum(timeline[lang]))
            validate_srt(out/f"captions_{lang}.srt",sum(timeline[lang]))
        result={"result":"pass","original_episode":original,"recovered_actual_scenes":7,
                "missing_scene":7,"audit_fixture_only":True,
                "tested":["FFmpeg camera motion","both voice tracks","bilingual captions",
                          "encoding","measured durations","full media decode"],
                "duration_seconds":{lang:sum(timeline[lang]) for lang in ("hi","en")},
                "provider_calls":0,"public_uploads":0}
        write_json("v1_recovery_audit.json",result)
        print(json.dumps(result),flush=True)

if __name__=="__main__":
    main()
