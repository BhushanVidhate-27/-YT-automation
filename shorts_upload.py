"""Private-only Shorts delivery, separate from documentary READY manifests."""
import json
import os
from pathlib import Path
import re

def deliver(service,folder,out,run_id,data):
    from drive_handoff import upload_file,list_children,download_json
    if not re.fullmatch(r"[0-9]+",run_id):
        raise ValueError("Invalid run ID")
    matches=list_children(service,folder,"SHORTS_READY.json")
    if matches:
        if len(matches)!=1: raise RuntimeError("Duplicate Shorts manifest")
        return matches[0]["id"],download_json(service,matches[0]["id"])
    names=["short_hi.mp4","short_en.mp4","thumbnail_hi.jpg","thumbnail_en.jpg","captions_hi.srt","captions_en.srt","short_report.json","script_hi.json","script_en.json"]
    files=[upload_file(service,folder,out/name) for name in names]
    manifest={"version":1,"kind":"shorts","production_id":"shorts-"+run_id,"status":"READY","youtube":{},"files":files,"titles":{lang:str(data[lang]["title"])[:85]+" #Shorts" for lang in ("hi","en")}}
    path=out/"SHORTS_READY.json"
    path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    item=upload_file(service,folder,path)
    return item["drive_id"],manifest

def upload(service,manifest_id,manifest,out):
    from youtube_uploader import youtube_client,existing_uploads,upload_private
    from drive_handoff import update_manifest,download_media
    if manifest.get("kind")!="shorts" or manifest.get("status") not in ("READY","PARTIAL","UPLOADED_PRIVATE"):
        raise ValueError("Invalid Shorts upload manifest")
    yt=youtube_client()
    known=existing_uploads(yt)
    expected={f["name"]:f for f in manifest["files"]}
    for lang in ("hi","en"):
        entry=manifest["youtube"].get(lang)
        marker="YT-AUTO-EPISODE:"+manifest["production_id"]+":"+lang
        if not entry:
            vid=known.get(marker)
            if not vid:
                name=f"short_{lang}.mp4"
                path=out/name
                # Always use checkpointed Drive bytes to recover safely after reruns.
                download_media(service,expected[name]["drive_id"],path)
                if path.stat().st_size!=int(expected[name]["size"]):
                    raise RuntimeError("Incomplete Shorts download")
                vid=upload_private(yt,path,manifest["titles"][lang],"Original AI-assisted short. Private test; review factual accuracy and visuals before publication. #Shorts\n\n"+marker,{"containsSyntheticMedia":True})
            manifest["youtube"][lang]={"id":vid,"privacy":"private"}
            manifest["status"]="PARTIAL"
            update_manifest(service,manifest_id,manifest)
        print("Private Shorts upload:",lang,manifest["youtube"][lang]["id"],flush=True)
    ids=[manifest["youtube"][l]["id"] for l in ("hi","en")]
    items=yt.videos().list(part="status",id=",".join(ids)).execute().get("items",[])
    states={v["id"]:v["status"]["privacyStatus"] for v in items}
    if any(states.get(i)!="private" for i in ids):
        raise RuntimeError("Shorts privacy verification failed")
    manifest["status"]="UPLOADED_PRIVATE"
    update_manifest(service,manifest_id,manifest)
    (out/"youtube_upload.json").write_text(json.dumps(manifest["youtube"],indent=2))
    return manifest["youtube"]
