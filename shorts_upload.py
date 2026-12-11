"""Public Shorts uploads; durable Drive checkpoints, independent of long-form."""
import hashlib
import json
import os
import re
import time
from pathlib import Path
import ancient_human_life as daily_life

LANGS=("hi","en")
REQUIRED=[f"{prefix}_{lang}.{ext}" for lang in LANGS for prefix,ext in (("short","mp4"),("thumbnail","jpg"),("captions","srt"),("script","json"))]+["short_report.json"]
if os.getenv("IMAGE_FIRST_MODE","false").lower()=="true":
    # All eight scene illustrations, reference DNA and visual provenance are
    # archived and hash-checked before any public upload.
    REQUIRED += ["style_lock.json","reference_manifest.json","scene_prompts.json",
                 "scene_image_manifest.json","character_anchor.png"]
    REQUIRED += ["scene_%03d.jpg"%i for i in range(8)]

def deliver(service,folder,out,run_id,data,*,brief=None):
    from drive_handoff import upload_file,list_children,download_json
    if not re.fullmatch(r"[0-9]+",run_id):
        raise ValueError("Invalid run ID")
    matches=list_children(service,folder,"SHORTS_READY.json")
    if matches:
        if len(matches)!=1: raise RuntimeError("Duplicate Shorts manifest")
        return matches[0]["id"],download_json(service,matches[0]["id"])
    if brief is not None:
        if brief.get("genre") in ("fictional-cartoon","pdf-ancient-history",daily_life.GENRE):
            from cartoon_fiction import validate_lock
        else:
            from shorts_catalog import validate_lock
        validate_lock(brief, data)
    files=[]
    for name in REQUIRED:
        path=out/name
        entry=upload_file(service,folder,path)
        if brief is not None:
            with path.open("rb") as f:
                entry["sha256"]=hashlib.file_digest(f,"sha256").hexdigest()
        files.append(entry)
    titles={lang:(str(data[lang]["title"]).strip()[:85]+" #Shorts") for lang in LANGS}
    manifest={"version":2,"kind":"shorts","production_id":"shorts-"+run_id,"status":"READY","target_privacy":"public","youtube":{},"files":files,"titles":titles}
    if brief is not None:
        manifest["catalog"]=brief
    path=out/"SHORTS_READY.json"
    path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    item=upload_file(service,folder,path)
    return item["drive_id"],manifest

def upload_public(yt,path,title,lang,marker,*,source_urls=()):
    from googleapiclient.http import MediaFileUpload
    from googleapiclient.errors import HttpError
    description=("Original animated cartoon comedy, fictional story with AI-assisted 2D acting and narration. #Shorts"
                 if not source_urls else "Original educational Short with AI-assisted illustrations and narration. #Shorts")
    if source_urls:
        description += ("\n\nSources\n" if lang=="en" else "\n\nस्रोत\n") + "\n".join(source_urls)
    request=yt.videos().insert(part="snippet,status",
        body={"snippet":{"title":title,"description":description+"\n\n"+marker,"categoryId":"24" if not source_urls else "27","defaultLanguage":lang,"tags":["Shorts","Cartoon","Comedy","Original Animation"] if not source_urls else ["Shorts"]},
              "status":{"privacyStatus":"public","selfDeclaredMadeForKids":False,"containsSyntheticMedia":True}},
        media_body=MediaFileUpload(str(path),mimetype="video/mp4",chunksize=8*1024*1024,resumable=True),notifySubscribers=False)
    failures=0
    while True:
        try:
            _,response=request.next_chunk()
            failures=0
            if response is not None:
                if not response.get("id"):raise RuntimeError("YouTube returned no ID")
                return response["id"]
        except (HttpError,OSError,TimeoutError) as exc:
            if isinstance(exc,HttpError) and exc.resp.status not in (429,500,502,503,504):raise
            failures+=1
            if failures>=6:raise
            time.sleep(min(60,2**failures))

def video_status(yt,vid):
    items=yt.videos().list(part="status",id=vid).execute().get("items",[])
    if len(items)!=1:raise RuntimeError("Uploaded video not visible to authenticated account")
    return items[0]["status"]

def wait_processed(yt,vid):
    for attempt in range(40):
        status=video_status(yt,vid)
        if status.get("privacyStatus")!="public":raise RuntimeError("YouTube did not accept public visibility")
        state=status.get("uploadStatus")
        if state=="processed":return
        if state in ("failed","rejected","deleted"):raise RuntimeError("YouTube processing failed: "+state)
        if attempt<39:time.sleep(15)
    raise RuntimeError("Processing pending; resume upload workflow without rendering again")

def upload(service,manifest_id,manifest,out,*,require_catalog=False):
    from youtube_uploader import youtube_client,existing_uploads,upload_caption
    from drive_handoff import update_manifest,download_media
    from googleapiclient.http import MediaFileUpload
    if manifest.get("kind")!="shorts" or manifest.get("target_privacy")!="public" or manifest.get("status") not in ("READY","PARTIAL","UPLOADED_PUBLIC"):
        raise ValueError("Invalid public Shorts upload manifest; old private manifests are not republished")
    if not re.fullmatch(r"shorts-[0-9]+",manifest["production_id"]):raise ValueError("Invalid production ID")
    brief=manifest.get("catalog")
    if require_catalog and not brief:
        raise ValueError("Automatic public upload requires a locked catalog episode")
    expected={f["name"]:f for f in manifest["files"]}
    if not set(REQUIRED)<=set(expected):raise ValueError("Incomplete Shorts manifest")
    yt=youtube_client()
    known=existing_uploads(yt)
    def fetch(name):
        path=out/name
        download_media(service,expected[name]["drive_id"],path)
        if path.stat().st_size!=int(expected[name]["size"]):raise RuntimeError("Incomplete Drive download")
        if brief:
            with path.open("rb") as f:
                if hashlib.file_digest(f,"sha256").hexdigest()!=expected[name].get("sha256"):
                    raise RuntimeError("Drive file differs from the verified render: " + name)
        return path
    sources=()
    if brief:
        if brief.get("genre") in ("fictional-cartoon","pdf-ancient-history",daily_life.GENRE):
            from cartoon_fiction import validate_lock
        else:
            from shorts_catalog import validate_lock
        scripts={lang:json.loads(fetch(f"script_{lang}.json").read_text(encoding="utf-8")) for lang in LANGS}
        validate_lock(brief, scripts)
        sources=brief["source_urls"]
        if any(manifest["titles"][lang]!=scripts[lang]["title"]+" #Shorts" for lang in LANGS):
            raise ValueError("Manifest titles differ from the locked episode")
    genre=brief.get("genre") if brief else None
    if daily_life.enabled() and genre!=daily_life.GENRE and not (
            genre=="pdf-ancient-history" and daily_life.allows_legacy_pdf_resume(manifest["production_id"].removeprefix("shorts-"))):
        raise ValueError("Fresh Shorts require an approved ancient daily-life topic before upload")
    if not daily_life.enabled() and os.getenv("PDF_TOPIC_MODE","false")=="true" and genre!="pdf-ancient-history":
        raise ValueError("Strict PDF production refuses legacy non-PDF upload")
    if os.getenv("IMAGE_FIRST_MODE","false")=="true":
        from reference_video import verify_scene_assets
        for name in REQUIRED:
            if name in ("style_lock.json","reference_manifest.json","scene_prompts.json","scene_image_manifest.json","character_anchor.png","short_report.json") or name.startswith("scene_"):
                fetch(name)
        result=verify_scene_assets(out)
        if result["style_lock_sha256"]!=brief["style_lock"]["style_lock_sha256"]:
            raise ValueError("Published artwork must match the reserved character lock")
    # Confirm both movies and thumbnails exist before any public upload.
    from shorts_production import verify_final
    from PIL import Image
    import subprocess
    for lang in LANGS:
        movie=fetch(f"short_{lang}.mp4")
        duration=float(subprocess.check_output(["ffprobe","-v","error","-show_entries","format=duration","-of","default=nw=1:nk=1",str(movie)],text=True,timeout=30))
        verify_final(movie,duration)
        thumb=fetch(f"thumbnail_{lang}.jpg")
        if thumb.stat().st_size>2_000_000:raise ValueError("Thumbnail too large")
        with Image.open(thumb) as image:image.verify()
    for lang in LANGS:
        entry=manifest["youtube"].get(lang)
        marker="YT-AUTO-EPISODE:"+manifest["production_id"]+":"+lang
        if not entry:
            vid=known.get(marker) or upload_public(yt,out/f"short_{lang}.mp4",manifest["titles"][lang],lang,marker,source_urls=sources)
            entry=manifest["youtube"][lang]={"id":vid}
            manifest["status"]="PARTIAL"
            update_manifest(service,manifest_id,manifest)
        vid=entry["id"]
        wait_processed(yt,vid)
        entry["privacy"]="public"
        if not entry.get("thumbnail_set"):
            from googleapiclient.errors import HttpError
            try:
                yt.thumbnails().set(videoId=vid,media_body=MediaFileUpload(str(out/f"thumbnail_{lang}.jpg"),mimetype="image/jpeg")).execute()
                entry["thumbnail_set"]=True
                entry.pop("thumbnail_warning",None)
            except HttpError as exc:
                # V1 may publish with YouTube's default thumbnail if the channel
                # specifically lacks custom-thumbnail permissions. No other
                # upload, processing, or public-visibility error is waived.
                message=str(exc).lower()
                if (os.getenv("ALLOW_DEFAULT_SHORTS_THUMBNAIL","false").lower()!="true"
                    or exc.resp.status!=403
                    or "doesn't have permissions to upload and set custom video thumbnails" not in message):
                    raise
                entry["thumbnail_set"]=False
                entry["thumbnail_warning"]="Custom thumbnail not permitted; YouTube default retained"
                print("WARNING:",lang,entry["thumbnail_warning"],flush=True)
            update_manifest(service,manifest_id,manifest)
        if os.getenv("ENABLE_CAPTION_UPLOAD","false").lower()=="true" and not entry.get("caption_uploaded"):
            entry["caption_id"]=upload_caption(yt,service,expected,lang,vid)
            entry["caption_uploaded"]=True
            update_manifest(service,manifest_id,manifest)
        print("Public Shorts:",lang,"https://www.youtube.com/watch?v="+vid,flush=True)
    for lang in LANGS:
        if video_status(yt,manifest["youtube"][lang]["id"]).get("privacyStatus")!="public":
            raise RuntimeError("Public visibility verification failed")
    manifest["status"]="UPLOADED_PUBLIC"
    update_manifest(service,manifest_id,manifest)
    (out/"youtube_upload.json").write_text(json.dumps(manifest["youtube"],indent=2))
    return manifest["youtube"]

def resume(run_id,*,require_catalog=False):
    from drive_handoff import drive_client,list_children,download_json
    if not re.fullmatch(r"[0-9]+",run_id):raise ValueError("Invalid original run ID")
    service=drive_client()
    folders=[f for f in list_children(service,os.environ["GOOGLE_DRIVE_FOLDER_ID"],"bilingual_short_"+run_id) if f.get("mimeType")=="application/vnd.google-apps.folder"]
    if len(folders)!=1:raise RuntimeError("Expected one completed Shorts folder")
    items=list_children(service,folders[0]["id"],"SHORTS_READY.json")
    if len(items)!=1:raise RuntimeError("Expected one completed Shorts manifest")
    manifest=download_json(service,items[0]["id"])
    if manifest.get("production_id")!="shorts-"+run_id:raise RuntimeError("Manifest run mismatch")
    out=Path("short_output")
    out.mkdir(exist_ok=True)
    return upload(service,items[0]["id"],manifest,out,require_catalog=require_catalog)

if __name__=="__main__":
    resume(os.environ["SHORTS_RESUME_RUN_ID"])
