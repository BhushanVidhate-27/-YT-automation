"""V2 production-only Drive plan, verified deliverables and idempotent public pair."""
import hashlib,json,os,re
from pathlib import Path
import shorts_bilingual as b
import cartoon_fiction as discovery
from shorts_stages import history, normalized
OUT=b.OUT
LANGS=("hi","en")
FILES=["short_brief.json","source_evidence.json","short_report.json","visual_review.json","doodle_plan.json"]+[f"{prefix}_{lang}.{ext}" for lang in LANGS for prefix,ext in (("short","mp4"),("thumbnail","jpg"),("captions","srt"),("script","json"),("timeline","json"),("visual_review","jpg"))]
if os.getenv("IMAGE_FIRST_MODE","false").lower()=="true":
    # The complete visual provenance must survive delivery and resume.
    FILES += ["style_lock.json","reference_manifest.json","scene_prompts.json",
              "scene_image_manifest.json","character_anchor.png"]
    FILES += ["scene_%03d.jpg"%i for i in range(8)]
def read(name):return json.loads((OUT/name).read_text(encoding="utf-8"))
def digest(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def context():
    from drive_handoff import drive_client,create_folder
    run=b.run_identity();service=drive_client();root=os.environ["GOOGLE_DRIVE_FOLDER_ID"]
    folder=create_folder(service,root,"bilingual_short_"+run)
    return service,root,folder,run
def item(service,folder,name):
    from drive_handoff import list_children
    rows=list_children(service,folder,name)
    if len(rows)>1:raise RuntimeError("Duplicate Drive checkpoint: "+name)
    return rows[0] if rows else None
def init():
    from drive_handoff import download_json,upload_file
    OUT.mkdir(exist_ok=True)
    service,root,folder,run=context()
    ready=item(service,folder,"V2_READY.json")
    plan_item=item(service,folder,"SHORTS_PLAN.json")
    if ready and not plan_item:raise RuntimeError("Missing production plan")
    if plan_item:
        plan=download_json(service,plan_item["id"])
        if plan.get("run_id")!=run or plan.get("pipeline")!="doodle-v2":raise RuntimeError("Wrong plan identity")
    else:
        refs,topics=history(service,root,run)
        # Exclude the earlier one-off V2 public test even though it did not reserve a plan.
        topics.add(normalized("Why thunder arrives after lightning"))
        brief,scripts,evidence=discovery.discover(refs,topics)
        refs,topics=history(service,root,run)
        if brief["source_id"] in refs or normalized(brief["topic"]) in topics:raise RuntimeError("Already reserved")
        plan={"run_id":run,"pipeline":"doodle-v2","brief":brief,"scripts":scripts,
              "evidence":[{"id":brief["source_id"]}],"source_evidence":evidence}
        b.save("SHORTS_PLAN.json",plan);upload_file(service,folder,OUT/"SHORTS_PLAN.json")
    brief=plan["brief"];evidence=plan["source_evidence"]
    discovery.validate_lock(brief,plan["scripts"])
    if hashlib.sha256(evidence["source"]["text"].encode()).hexdigest()!=brief["source_sha256"]:raise ValueError("Source evidence hash mismatch")
    topic,scripts=discovery.validate_plan(evidence["editorial"],evidence["source"])
    if topic!=brief["topic"] or scripts!=plan["scripts"]:raise ValueError("Stored script mismatch")
    b.save("short_brief.json",brief);b.save("source_evidence.json",evidence)
    for lang,script in scripts.items():b.save("script_"+lang+".json",script)
    with open(os.environ["GITHUB_OUTPUT"],"a") as f:f.write("ready="+str(bool(ready)).lower()+"\n")
    print("V2 reserved ORIGINAL cartoon:",brief["topic"],"fiction:",brief["genre"],flush=True)
def verify(out):
    from shorts_production import verify_final
    report=json.loads((out/"short_report.json").read_text())
    quality=json.loads((out/"visual_review.json").read_text())
    verified_models={"jailbreak/claude-sonnet-4-6"}
    if os.getenv("GEMINI_API_KEY"):
        verified_models.add(os.getenv("GEMINI_MODEL","gemini-3.5-flash-lite"))
    if os.getenv("IMAGE_FIRST_MODE","false").lower()=="true":
        from reference_video import verify_scene_assets,image_provider
        lock=verify_scene_assets(out)
        if not report.get("scene_assets_verified") or report.get("visual_style_lock_sha256")!=lock["style_lock_sha256"]:
            raise ValueError("Reference-locked image QC missing")
        if report.get("director_models")!=[image_provider()]*8:
            raise ValueError("Unexpected image scene generator")
    elif not report.get("director_models") or any(x not in verified_models for x in report["director_models"]):
        raise ValueError("Unverified cartoon director model")
    for lang in LANGS:
        timeline=json.loads((out/f"timeline_{lang}.json").read_text())
        verify_final(out/f"short_{lang}.mp4",sum(timeline))
        if quality[lang]["active_motion_fraction"]<.25 or len(quality[lang]["beats"])!=len(timeline):raise ValueError("Motion review incomplete")
def deliver():
    from drive_handoff import download_json,upload_file
    service,root,folder,run=context()
    if item(service,folder,"V2_READY.json"):return
    verify(OUT)
    entries=[]
    for name in FILES:
        path=OUT/name
        row=upload_file(service,folder,path)
        row["sha256"]=digest(path);entries.append(row)
    manifest={"pipeline":"doodle-v2","run_id":run,"status":"READY","files":entries,"youtube":{}}
    b.save("V2_READY.json",manifest)
    upload_file(service,folder,OUT/"V2_READY.json")
def publish():
    from drive_handoff import download_json,download_media,update_manifest
    from shorts_upload import upload_public,wait_processed
    from youtube_uploader import youtube_client,existing_uploads
    service,root,folder,run=context()
    ready=item(service,folder,"V2_READY.json")
    if not ready:raise RuntimeError("No complete V2 delivery")
    manifest=download_json(service,ready["id"])
    if manifest.get("pipeline")!="doodle-v2" or manifest.get("run_id")!=run or manifest.get("status") not in ("READY","PARTIAL","UPLOADED_PUBLIC"):raise ValueError("Invalid manifest")
    entries={f["name"]:f for f in manifest["files"]}
    if set(entries)!=set(FILES):raise ValueError("Incomplete V2 delivery")
    for name in FILES:
        path=OUT/name;row=entries[name]
        if not path.is_file() or digest(path)!=row["sha256"]:download_media(service,row["drive_id"],path)
        if path.stat().st_size!=int(row["size"]) or digest(path)!=row["sha256"]:raise ValueError("Artifact hash mismatch "+name)
    verify(OUT)
    brief=read("short_brief.json");evidence=read("source_evidence.json")
    if hashlib.sha256(evidence["source"]["text"].encode()).hexdigest()!=brief["source_sha256"]:raise ValueError("Evidence hash mismatch")
    topic,scripts=discovery.validate_plan(evidence["editorial"],evidence["source"])
    discovery.validate_lock(brief,scripts)
    if topic!=brief["topic"] or any(read("script_"+lang+".json")!=scripts[lang] for lang in LANGS):raise ValueError("Unverified script")
    yt=youtube_client();known=existing_uploads(yt)
    for lang in LANGS:
        marker="YT-AUTO-EPISODE:doodle-v2-"+run+":"+lang
        entry=manifest["youtube"].get(lang)
        if not entry:
            vid=known.get(marker) or upload_public(yt,OUT/f"short_{lang}.mp4",scripts[lang]["title"]+" #Shorts",lang,marker,source_urls=brief["source_urls"])
            entry=manifest["youtube"][lang]={"id":vid,"url":"https://www.youtube.com/shorts/"+vid}
            manifest["status"]="PARTIAL";update_manifest(service,ready["id"],manifest)
        wait_processed(yt,entry["id"])
        entry["privacy"]="public";entry["processed"]=True
        update_manifest(service,ready["id"],manifest)
        b.save("V2_PUBLIC_UPLOAD.json",manifest["youtube"])
        print("V2 public processed:",lang,entry["url"],flush=True)
    manifest["status"]="UPLOADED_PUBLIC";update_manifest(service,ready["id"],manifest)
if __name__=="__main__":
    import sys
    {"init":init,"deliver":deliver,"publish":publish}[sys.argv[1]]()
