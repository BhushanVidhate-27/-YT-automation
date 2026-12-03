"""Quarantine rejected images and audit information; never a production image source."""
import hashlib, io, json, os, re, tempfile, zipfile
from pathlib import Path
from PIL import Image

_folders={}
def active():
    return os.getenv("MANUAL_FULL_PIPELINE")=="true" and os.getenv("LEGACY_TEST")!="true"

def safe(value):
    return re.sub(r"[^A-Za-z0-9_-]","_",str(value))[:100]

def location(kind,episode):
    from drive_handoff import drive_client,create_folder
    lang=os.environ["MIGRATION_LANGUAGE"]
    key=(lang,kind,str(episode))
    if key not in _folders:
        service=drive_client()
        root=create_folder(service,os.environ["GOOGLE_DRIVE_FOLDER_ID"],"Rejected Materials")
        folder=create_folder(service,root,lang+"-"+safe(kind)+"-"+safe(episode))
        _folders[key]=(service,root,folder)
    return _folders[key]

def save(raw,kind,episode,index,entry,issues,source=None):
    if not active():return
    from drive_handoff import upload_file
    digest=hashlib.sha256(raw).hexdigest()
    service,root,folder=location(kind,episode)
    with Image.open(io.BytesIO(raw)) as im:
        ext={"JPEG":"jpg","PNG":"png","WEBP":"webp"}.get(im.format,"bin")
    base="scene-%03d-"%int(index)+digest
    record={"status":"REJECTED_NOT_APPROVED_FOR_PUBLICATION","episode":str(episode),"language":os.environ["MIGRATION_LANGUAGE"],"kind":kind,"scene":int(index),"sha256":digest,
            "original_filename":base+"."+ext,"storyboard":entry,"review_issues":issues,"provenance":source or {}}
    with tempfile.TemporaryDirectory() as temp:
        p=Path(temp)/(base+"."+ext)
        p.write_bytes(raw)
        result=upload_file(service,folder,p)
        record["image_drive_id"]=result["drive_id"]
        metadata=json.dumps(record,ensure_ascii=False,sort_keys=True,indent=2)
        meta=Path(temp)/(base+"-"+hashlib.sha256(metadata.encode()).hexdigest()[:16]+".json")
        meta.write_text(metadata,encoding="utf-8")
        upload_file(service,folder,meta)
    print("Rejected artwork archived",kind,index,digest[:12],flush=True)

def save_long(path,entry,index,issues):
    import episode_checkpoint
    if not active():return
    path=Path(path)
    source=path.with_suffix(".source.json")
    save(path.read_bytes(),"long",episode_checkpoint.episode_id(),index,entry,issues,json.loads(source.read_text()) if source.exists() else {})

def save_short(raw,shot,index,reason,request=None):
    if not active():return
    save(raw,"short",os.getenv("SHORTS_RESUME_RUN_ID") or os.environ["GITHUB_RUN_ID"],index,shot,[str(reason)],{"generation_prompt":request} if request else {})

def backfill():
    """Read immutable long checkpoint snapshots; never mutate the active pointer."""
    import episode_checkpoint as ep
    from drive_handoff import download_media
    service,_,_,pointer=ep.connect()
    if not pointer: 
        print("No long-form checkpoint to backfill",flush=True)
        return
    episode=pointer["episode"]
    _,root,folder=location("long",episode)
    print("Rejected materials folder: https://drive.google.com/drive/folders/"+root,flush=True)
    seen=set()
    latest={}
    for batch in pointer.get("batches",[]):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"batch.zip"
            download_media(service,batch["id"],path)
            if ep.sha(path)!=batch["sha256"]:raise RuntimeError("Checkpoint ZIP checksum mismatch")
            with zipfile.ZipFile(path) as z:
                for name in z.namelist():
                    if name in ("manual_image_review.json","visual_plan.json") or re.fullmatch(r"scenes/image_\d+\.(jpg|source\.json)",name):
                        latest[name]=z.read(name)
        if "manual_image_review.json" not in latest:continue
        plan=json.loads(latest.get("visual_plan.json",b"[]"))
        for idx,row in json.loads(latest["manual_image_review.json"]).items():
            if not str(idx).isdigit() or not isinstance(row,dict):continue
            i=int(idx)
            raw=latest.get("scenes/image_%03d.jpg"%i)
            if not raw:continue
            sha=hashlib.sha256(raw).hexdigest()
            if (i,sha) in seen:continue
            rejection=next((v for v in [row]+list(row.get("attempt_history",[])) if v.get("passed") is False and v.get("sha256")==sha),None)
            if rejection is None:continue
            source=json.loads(latest.get("scenes/image_%03d.source.json"%i,b"{}"))
            entry=plan[i] if isinstance(plan,list) and i<len(plan) else {"historical_prompt_unavailable":True}
            save(raw,"long",episode,i,entry,rejection.get("issues",[]),source)
            seen.add((i,sha))
    print("Historical rejected illustrations archived:",len(seen),flush=True)

if __name__=="__main__":
    if not active():raise SystemExit("Archive requires full-pipeline language credentials")
    if os.getenv("MIGRATION_LANGUAGE") not in ("hi","en"):raise SystemExit("Unsupported language")
    backfill()
