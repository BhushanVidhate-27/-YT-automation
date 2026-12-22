"""Same-job Shorts stages with local recovery and a durable Drive plan ledger."""
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path
import shorts_bilingual as b
import shorts_catalog as catalog
from ancient_human_life import GENRE as DAILY_LIFE_GENRE, enabled as daily_life_enabled

OUT=b.OUT

def read(name):
    return json.loads((OUT/name).read_text(encoding="utf-8"))

def data():
    return {lang:read(f"script_{lang}.json") for lang in ("hi","en")}

identity = b.run_identity

def normalized(topic):
    return " ".join(re.findall(r"\w+",topic.casefold()))

def history(service,root,run_id):
    from drive_handoff import list_children,download_json
    refs=set()
    topics=set()
    for folder in list_children(service,root):
        if not folder["name"].startswith("bilingual_short_") or folder["name"]=="bilingual_short_"+run_id:
            continue
        if folder.get("mimeType")!="application/vnd.google-apps.folder":
            continue
        plans=list_children(service,folder["id"],"SHORTS_PLAN.json")
        if len(plans)>1:
            raise RuntimeError("Duplicate historical Shorts plans")
        if plans:
            plan=download_json(service,plans[0]["id"])
            refs.update(x["id"] for x in plan["evidence"])
            topics.add(normalized(plan["brief"]["topic"]))
    return refs,topics


def select_catalog():
    history = read("shorts_history.json")
    if daily_life_enabled():
        import cartoon_fiction as fiction
        variant=os.getenv("SHORTS_TOPIC_VARIANT","v1")
        brief, scripts, _ = fiction.plan(variant, set(history["ids"]), set(history["topics"]),
                                          preflight=preflight_candidate)
        print("Selected ancient everyday-life episode:",brief["catalog_id"],flush=True)
    elif os.getenv("CARTOON_MODE") == "true":
        import cartoon_fiction as fiction
        brief, scripts = fiction.select(set(history["ids"]), set(history["topics"]))
        print("Selected approved cartoon episode:",brief["catalog_id"],flush=True)
    else:
        brief, scripts = catalog.select(set(history["ids"]), set(history["topics"]))
        print("Selected source-backed episode:", brief["catalog_id"], flush=True)
    b.save("short_brief.json", brief)
    b.save("reference_research.json", {"evidence":[{"id":brief["catalog_id"]}], "failures":[]})
    for lang, script in scripts.items():
        b.save(f"script_{lang}.json", script)


def checked_plan():
    brief = read("short_brief.json")
    scripts = data()
    if brief.get("genre") in ("fictional-cartoon","pdf-ancient-history",DAILY_LIFE_GENRE):
        import cartoon_fiction as fiction
        fiction.validate_lock(brief, scripts)
    elif os.getenv("SHORTS_CATALOG_REQUIRED") == "true":
        catalog.validate_lock(brief, scripts)
    return brief, scripts

def init():
    from drive_handoff import drive_client,list_children,create_folder,download_json
    service=drive_client()
    root=os.environ["GOOGLE_DRIVE_FOLDER_ID"]
    run_id=identity()
    restored=OUT/"stage_identity.json"
    if restored.is_file() and read(restored.name).get("run_id")!=run_id:
        raise RuntimeError("Recovery artifact belongs to a different original episode")
    folder_name = "bilingual_short_" + run_id
    resuming = bool(os.getenv("SHORTS_RESUME_RUN_ID"))
    if resuming:
        matches = [row for row in list_children(service, root, folder_name)
                   if row.get("mimeType") == "application/vnd.google-apps.folder"]
        if len(matches) != 1:
            raise RuntimeError("Resume needs one existing Shorts folder for the original run ID")
        folder = matches[0]["id"]
    else:
        folder = create_folder(service, root, folder_name)
    ready=list_children(service,folder,"SHORTS_READY.json")
    plans=list_children(service,folder,"SHORTS_PLAN.json")
    if len(ready)>1 or len(plans)>1:
        raise RuntimeError("Duplicate Shorts manifests")
    if resuming and not (ready or plans):
        raise RuntimeError("Original run has no saved Shorts plan or completed manifest")
    if ready:
        manifest=download_json(service,ready[0]["id"])
        if manifest.get("production_id")!="shorts-"+run_id:
            raise RuntimeError("Manifest run mismatch")
    elif plans:
        plan=download_json(service,plans[0]["id"])
        if plan["run_id"]!=run_id:
            raise RuntimeError("Plan run mismatch")
        if plan["brief"].get("genre") in ("fictional-cartoon","pdf-ancient-history",DAILY_LIFE_GENRE):
            import cartoon_fiction as fiction
            fiction.validate_lock(plan["brief"], plan["scripts"])
        elif os.getenv("SHORTS_CATALOG_REQUIRED") == "true":
            catalog.validate_lock(plan["brief"], plan["scripts"])
        b.save("reference_research.json",{"evidence":plan["evidence"],"failures":[]})
        b.save("short_brief.json",plan["brief"])
        for lang,script in plan["scripts"].items():
            b.validate_script(script,lang)
            path=OUT/f"script_{lang}.json"
            if path.is_file() and read(path.name)!=script:
                raise RuntimeError("Recovered script does not match durable plan")
            b.save(path.name,script)
    refs,topics=history(service,root,run_id) if not ready else (set(),set())
    b.save("shorts_history.json",{"ids":sorted(refs),"topics":sorted(topics)})
    b.save("stage_identity.json",{"run_id":run_id})
    with open(os.environ["GITHUB_OUTPUT"],"a") as f:
        f.write("ready="+str(bool(ready)).lower()+"\n")
        f.write("planned="+str(bool(plans)).lower()+"\n")
    print("Existing ready manifest:",bool(ready),"existing plan:",bool(plans),flush=True)

def reserve():
    from drive_handoff import drive_client,create_folder,upload_file,list_children,download_json
    service=drive_client()
    root=os.environ["GOOGLE_DRIVE_FOLDER_ID"]
    run_id=identity()
    folder=create_folder(service,root,"bilingual_short_"+run_id)
    evidence=read("reference_research.json")["evidence"]
    brief,scripts=checked_plan()
    for lang,script in scripts.items(): b.validate_script(script,lang)
    plan={"run_id":run_id,"evidence":evidence,"brief":brief,"scripts":scripts}
    existing=list_children(service,folder,"SHORTS_PLAN.json")
    if existing:
        if len(existing)!=1 or download_json(service,existing[0]["id"])!=plan:
            raise RuntimeError("Conflicting existing plan")
        return
    refs,topics=history(service,root,run_id)
    if refs.intersection(x["id"] for x in evidence) or normalized(brief["topic"]) in topics:
        raise RuntimeError("Duplicate reference or exact normalized topic; production stopped")
    b.save("SHORTS_PLAN.json",plan)
    upload_file(service,folder,OUT/"SHORTS_PLAN.json")

def file_hash(path):
    digest=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            digest.update(chunk)
    return digest.hexdigest()

def outputs(stage):
    if stage=="discovery": return [OUT/"reference_metadata.json"]
    if stage=="captions": return [OUT/"reference_research.json"]
    if stage=="storyboard": return [OUT/"short_brief.json",OUT/"script_hi.json",OUT/"script_en.json"]
    if stage=="catalog": return outputs("storyboard") + [OUT/"reference_research.json"]
    if stage.startswith("voice-"):
        lang=stage[-2:]
        files=[OUT/f"{lang}_{i}.wav" for i in range(len(data()[lang]["beats"]))]+[OUT/f"timeline_{lang}.json"]
        if os.getenv("SHORTS_VOICE_PROVIDER","legacy")=="google":
            files.append(OUT/f"voice_provider_{lang}.json")
            if read(f"voice_provider_{lang}.json").get("provider")=="google-gemini-tts":
                files.extend([OUT/f"narration_{lang}.wav",OUT/f"voice_alignment_{lang}.json"])
        return files
    if stage=="keyframes":
        frames=[OUT/f"key_{lang}_{i}.jpg" for lang in ("hi","en") for i in range(len(data()[lang]["beats"]))]
        if os.getenv("IMAGE_FIRST_MODE","false").lower()=="true":
            frames += [OUT/name for name in ("reference_manifest.json","style_lock.json",
                        "scene_prompts.json","scene_image_manifest.json","character_anchor.png","scene_cache.json")]
            frames += [OUT/f"scene_{i:03d}.jpg" for i in range(len(data()["en"]["beats"]))]
        return frames
    if stage=="kaggle": return [p for lang in ("hi","en") for p in [OUT/f"motion_paths_{lang}.json",*[Path(v) for v in read(f"motion_paths_{lang}.json").values()]]]
    if stage=="edit": return [OUT/f"{prefix}_{lang}.{ext}" for lang in ("hi","en") for prefix,ext in (("short","mp4"),("captions","srt"),("captions","ass"))]
    if stage=="quality": return [OUT/"short_report.json"]
    if stage=="thumbnails": return [OUT/f"thumbnail_{lang}.jpg" for lang in ("hi","en")]
    return []

EDIT_ENCODING_VERSION=3


def checkpoint(stage,fn):
    path=OUT/"stage_checkpoints.json"
    records=read(path.name) if path.is_file() else {}
    key=stage if stage not in ("primary","fallback") else "storyboard"
    previous=records.get(key,{})
    version=EDIT_ENCODING_VERSION if key=="edit" else None
    try:
        files=outputs(key)
        if previous.get("run_id")==identity() and previous.get("status")=="complete" and previous.get("encoding_version")==version and files and previous.get("files")=={str(p):file_hash(p) for p in files}:
            print("Validated checkpoint:",key,flush=True)
            return
    except (OSError,ValueError,KeyError):
        pass
    order=["discovery","captions","storyboard","catalog","reserve","voice-hi","voice-en","keyframes","kaggle","edit","quality","thumbnails","package","upload"]
    if key in order and key not in ("reserve","package","upload"):
        for downstream in order[order.index(key)+1:]:
            records.pop(downstream,None)
        if key in ("discovery","captions"):
            for name in ("short_brief.json","script_hi.json","script_en.json"):
                (OUT/name).unlink(missing_ok=True)
        if key=="storyboard" and previous.get("status")=="complete":
            for name in ("short_brief.json","script_hi.json","script_en.json"):
                (OUT/name).unlink(missing_ok=True)
    start=time.monotonic()
    print("START",stage,flush=True)
    try:
        fn()
        records[key]={"run_id":identity(),"status":"complete","seconds":round(time.monotonic()-start,2),"files":{str(p):file_hash(p) for p in outputs(key)}}
        if version is not None:
            records[key]["encoding_version"]=version
    except BaseException as exc:
        records[key]={"run_id":identity(),"status":"failed","seconds":round(time.monotonic()-start,2),"error":type(exc).__name__}
        raise
    finally:
        tmp=path.with_suffix(".tmp")
        tmp.write_text(json.dumps(records,indent=2),encoding="utf-8")
        tmp.replace(path)
        print("END",stage,records[key]["status"],records[key]["seconds"],"seconds",flush=True)


def image_first_keyframes():
    """Use actual generated stills with one reference-image DNA; shared across languages."""
    from reference_video import render_short_keyframes, verify_scene_assets
    from shutil import copyfile
    brief, scripts=checked_plan()
    shots=render_short_keyframes(
        scripts["en"]["beats"], OUT,
        locked_style=brief.get("style_lock"),
        last_pass=os.getenv("SHORTS_SCENE_RETRY_PASS")=="true",
    )
    if len(shots)!=len(scripts["hi"]["beats"]):
        raise ValueError("Image-first English/Hindi beat count mismatch")
    verify_scene_assets(OUT)
    for lang in ("hi","en"):
        for i,source in enumerate(shots):
            copyfile(source,OUT/f"key_{lang}_{i}.jpg")
    print("Reference-locked illustrated keyframes:",len(shots),flush=True)

def image_first_motion():
    """Motion is deterministic camera pans/zooms on illustrated scenes, not AI video."""
    from reference_video import ken_burns, verify_scene_assets
    verify_scene_assets(OUT)
    timings=timeline()
    scripts=data()
    for lang in ("hi","en"):
        paths={}
        if len(timings[lang])!=len(scripts[lang]["beats"]):
            raise ValueError("Narration timing and storyboard mismatch")
        for i,seconds in enumerate(timings[lang]):
            src=OUT/f"key_{lang}_{i}.jpg"
            dest=OUT/f"motion_img_{lang}_{i}.mp4"
            ken_burns(src,dest,float(seconds)+.15,orientation="portrait",
                      direction=1 if i%2==0 else -1)
            paths[str(i)]=str(dest)
        b.save(f"motion_paths_{lang}.json",paths)
    print("Illustrated Ken Burns shots rendered and aligned to narration",flush=True)

def image_first_thumbnails():
    from PIL import Image,ImageOps,ImageDraw,ImageFont
    scripts=data()
    for lang in ("hi","en"):
        with Image.open(OUT/"key_en_0.jpg") as src:
            im=ImageOps.fit(src.convert("RGB"),(720,1280))
        # Keep the exact same scene character and palette, not an unrelated thumbnail.
        im.save(OUT/f"thumbnail_{lang}.jpg",quality=93)
    print("Character-consistent illustrated thumbnails",flush=True)

def image_first_quality():
    from reference_video import verify_scene_assets
    quality=verify_scene_assets(OUT)
    b.quality_stage(timeline())
    report=read("short_report.json")
    report.update(
      motion="reference-image illustrations with synchronized slow camera pans and zooms",
      scene_image_count=quality["scene_count"],
      visual_style_lock_sha256=quality["style_lock_sha256"],
      scene_assets_verified=True,
      reference_conditioned=True,
    )
    b.save("short_report.json",report)

def script_fingerprint(script):
    return hashlib.sha256(json.dumps(script, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def preflight_candidate(brief, scripts, source):
    """Before locking a new episode, screen claims and measure both narrations."""
    from manual_pipeline import check_editorial_claims
    for lang in ("hi", "en"):
        script=scripts[lang]
        narrative=" ".join(beat["narration"] for beat in script["beats"])
        check_editorial_claims(lang, script["title"][:88]+" #Shorts", narrative, source["text"])
    # Keep failures isolated from accepted files and Drive. Only promote audio
    # from a complete bilingual candidate. b.voices is synchronous.
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        candidate=Path(tmp)
        original=b.OUT
        b.OUT=candidate
        try:
            times=b.voices(scripts)
            for lang in ("hi","en"):
                b.save(f"timeline_{lang}.json", times[lang])
        finally:
            b.OUT=original
        recorded={}
        for lang in ("hi","en"):
            files=[candidate/f"{lang}_{i}.wav" for i in range(len(scripts[lang]["beats"]))]
            files += [candidate/f"{key}_{lang}.json" for key in ("timeline","voice_provider")]
            if json.loads(files[-1].read_text(encoding="utf-8")).get("provider")=="google-gemini-tts":
                files += [candidate/f"narration_{lang}.wav", candidate/f"voice_alignment_{lang}.json"]
            recorded[lang]={"script_sha256":script_fingerprint(scripts[lang]),
                            "files":{f.name:file_hash(f) for f in files}}
        for record in recorded.values():
            for name in record["files"]:
                (candidate/name).replace(OUT/name)
        aggregate=candidate/"audio_timeline.json"
        if aggregate.is_file():
            aggregate.replace(OUT/aggregate.name)
        b.save("voice_preflight.json",{"run_id":identity(),"lanes":recorded})


def reuse_preflight_voice(lang, script):
    try:
        proof=read("voice_preflight.json")
        record=proof["lanes"][lang]
        if proof["run_id"]!=identity() or record["script_sha256"]!=script_fingerprint(script):
            return False
        expected={path.name for path in outputs("voice-"+lang)}
        files=record["files"]
        return expected.issubset(files) and all(
            Path(name).name==name and file_hash(OUT/name)==checksum
            for name,checksum in files.items()
        )
    except (OSError, ValueError, KeyError, TypeError):
        return False


def voice(lang):
    _,scripts=checked_plan()
    if reuse_preflight_voice(lang,scripts[lang]):
        print("Reusing measured preflight audio:",lang,flush=True)
        return
    timeline=b.voices(scripts,(lang,))
    b.save(f"timeline_{lang}.json",timeline[lang])

def timeline():
    return {lang:read(f"timeline_{lang}.json") for lang in ("hi","en")}

def publish_current_run():
    from shorts_upload import resume
    if os.getenv("SHORTS_PUBLIC_UPLOAD") != "true":
        raise RuntimeError("Public posting is disabled for this Shorts production run")
    if os.getenv("SHORTS_CATALOG_REQUIRED") == "true":
        return resume(identity(), require_catalog=True)
    return resume(identity())


def package():
    brief, scripts = checked_plan()
    b.package(scripts, run_id=identity(), brief=brief if brief.get("catalog_id") else None)

def main(stage):
    OUT.mkdir(exist_ok=True)
    from shorts_text import primary,fallback
    stages={
        "catalog":select_catalog,
        "discovery":lambda:b.research(metadata_only=True),
        "captions":lambda:b.research(cached_metadata=read("reference_metadata.json")["videos"],excluded_ids=read("shorts_history.json")["ids"]),
        "primary":lambda:b.scripts(read("reference_research.json")["evidence"],primary,resume=True),
        "fallback":lambda:b.scripts(read("reference_research.json")["evidence"],fallback,resume=True),
        "reserve":reserve,
        "voice-hi":lambda:voice("hi"),"voice-en":lambda:voice("en"),
        "keyframes":image_first_keyframes if os.getenv("IMAGE_FIRST_MODE")=="true" else lambda:b.keyframes(checked_plan()[1], shared=os.getenv("SHORTS_CATALOG_REQUIRED") == "true"),
        "kaggle":image_first_motion if os.getenv("IMAGE_FIRST_MODE")=="true" else lambda:b.motion_stage(checked_plan()[1], shared=os.getenv("SHORTS_CATALOG_REQUIRED") == "true"),
        "edit":lambda:b.edit_stage(data(),timeline()),
        "quality":image_first_quality if os.getenv("IMAGE_FIRST_MODE")=="true" else lambda:b.quality_stage(timeline()),
        "thumbnails":image_first_thumbnails if os.getenv("IMAGE_FIRST_MODE")=="true" else lambda:b.thumbnails(data()),
        "package":package,
        "upload":publish_current_run,
    }
    if stage=="init":
        init()
    else:
        checkpoint(stage,stages[stage])

if __name__=="__main__":
    main(sys.argv[1])
