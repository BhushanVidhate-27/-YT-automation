"""Durable, per-language, per-visibility long-form checkpoints in Drive."""
import hashlib
import json
import os
import re
import tempfile
import zipfile
from pathlib import Path

ROOT=Path("output")
_state=None
_ticks=0

def enabled():
    return os.getenv("MANUAL_FULL_PIPELINE")=="true" and os.getenv("LEGACY_TEST")!="true" and os.getenv("MIGRATION_LANGUAGE") in ("hi","en")

def allowed(name):
    return bool(re.fullmatch(r"(?:image_request_audit\.json|blocked_image_prompts\.json|pending_visuals\.json|topic_selection\.json|discovery\.json|manual_reference\.json|kaggle_image_batch\.json|manual_image_review\.json|audience_strategy\.json|section_\d+\.json|script\.json|script_audit\.json|character_bible[^/]*\.(?:json|sha256)|visual_plan[^/]*\.(?:json|sha256)|hindi_scenes[^/]*\.(?:json|sha256)|scenes/(?:image_\d+\.(?:jpg|source\.json)|audio_[^/]+\.(?:wav|mp3|json)|clip_(?:en|hi)_\d+\.mp4(?:\.cache\.json)?))",name))

def sha(p):
    with Path(p).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def local_files():
    return {str(p.relative_to(ROOT)):p for p in ROOT.rglob("*") if p.is_file() and allowed(p.relative_to(ROOT).as_posix()) and p.stat().st_size>0}

def connect():
    from drive_handoff import drive_client, create_folder, list_children, download_json
    s=drive_client()
    lang=os.environ["MIGRATION_LANGUAGE"]
    mode="public" if os.getenv("MANUAL_PUBLIC_RELEASE")=="true" else "private" if os.getenv("MANUAL_PRIVATE_TEST")=="true" else "preview"
    folder=create_folder(s,os.environ["GOOGLE_DRIVE_FOLDER_ID"],"long-checkpoint-"+lang+"-"+mode)
    items=list_children(s,folder,"active.json")
    if len(items)>1:raise RuntimeError("Ambiguous active checkpoint")
    pointer=download_json(s,items[0]["id"]) if items else None
    return s,folder,items,pointer

def start():
    global _state
    if not enabled() or _state is not None:return
    from drive_handoff import create_folder, list_children, download_media, download_json, update_manifest, upload_file
    s,folder,items,pointer=connect()
    requested=os.getenv("RESUME_RUN_ID","")
    if requested and not re.fullmatch(r"\d+",requested):raise ValueError("Invalid resume run ID")
    if pointer and pointer.get("status")=="active":
        episode=pointer["episode"]
        if requested and requested!=episode:raise RuntimeError("Another episode is active; refusing to mix checkpoints")
        dest=create_folder(s,folder,"episode-"+episode)
        # Restore immutable ZIP deltas in order. Never restore unrelated files.
        for batch in pointer.get("batches",[]):
            with tempfile.TemporaryDirectory() as tmp:
                archive=Path(tmp)/"batch.zip"
                download_media(s,batch["id"],archive)
                if sha(archive)!=batch["sha256"]:raise RuntimeError("Checkpoint ZIP checksum mismatch")
                with zipfile.ZipFile(archive) as z:
                    for member in z.infolist():
                        if not allowed(member.filename) or member.is_dir():raise RuntimeError("Unexpected checkpoint member")
                        path=ROOT/member.filename
                        path.parent.mkdir(parents=True,exist_ok=True)
                        path.write_bytes(z.read(member))
        print("Resuming Drive episode",episode,"files",len(local_files()),flush=True)
    else:
        episode=requested or os.environ["GITHUB_RUN_ID"]
        if requested and not (ROOT/"discovery.json").is_file():
            raise RuntimeError("Requested old GitHub checkpoint not restored; refusing to restart from scratch")
        dest=create_folder(s,folder,"episode-"+episode)
        pointer={"episode":episode,"status":"active","batches":[],"files":{}}
        if items:
            update_manifest(s,items[0]["id"],pointer)
        else:
            with tempfile.TemporaryDirectory() as tmp:
                p=Path(tmp)/"active.json";p.write_text(json.dumps(pointer))
                result=upload_file(s,folder,p)
                items=[{"id":result["drive_id"]}]
    _state=(s,dest,items[0]["id"],pointer)
    print("Active long-form episode",episode,flush=True)

def flush(force=False):
    global _ticks
    if not enabled():return
    start()
    _ticks+=1
    if not force and _ticks%5:return
    from drive_handoff import upload_file,update_manifest
    s,dest,active_id,pointer=_state
    files=local_files()
    changes={}
    for name,p in files.items():
        digest=sha(p)
        if pointer["files"].get(name)!=digest:changes[name]=(p,digest)
    if not changes:return
    with tempfile.TemporaryDirectory() as tmp:
        archive=Path(tmp)/"batch.zip"
        with zipfile.ZipFile(archive,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=1) as z:
            for name,(p,digest) in changes.items():z.write(p,name)
        checksum=sha(archive)
        saved=upload_file(s,dest,archive,name="delta-"+checksum+".zip")
        next_pointer={**pointer,"batches":pointer["batches"]+[{"id":saved["drive_id"],"sha256":checksum}],"files":{**pointer["files"],**{k:v[1] for k,v in changes.items()}}}
        update_manifest(s,active_id,next_pointer)
        pointer.update(next_pointer)
    print("Drive checkpoint committed",len(changes),"new/updated assets; episode",pointer["episode"],flush=True)

def episode_id():
    if not enabled():return os.environ["GITHUB_RUN_ID"]
    start()
    return _state[3]["episode"]

def finish():
    if not enabled():return
    start()
    from drive_handoff import update_manifest
    s,_,active_id,pointer=_state
    update_manifest(s,active_id,{**pointer,"status":"complete"})
    print("Drive episode marked complete",pointer["episode"],flush=True)

if __name__=="__main__":
    start()
    flush(force=True)
