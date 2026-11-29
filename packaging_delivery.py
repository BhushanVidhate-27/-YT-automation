"""Approved per-episode packaging: verified Drive copy is the upload source."""
import hashlib,json,time
from pathlib import Path
from PIL import Image

def digest(path):
    with Path(path).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def build_package(code,episode,report,thumb):
    if code not in ("hs","es","hl","el") or not str(episode).isdigit():raise ValueError("Invalid packaging identity")
    with Image.open(thumb) as im:
        w,h=im.size
        if im.format!="JPEG" or min(w,h)<640 or (w*16!=h*9 if code.endswith("s") else w*9!=h*16):
            raise ValueError("Invalid thumbnail dimensions or format")
    sha=digest(thumb)
    if sha!=report["thumbnail_sha256"]:raise ValueError("Thumbnail changed after review")
    return {"schema":1,"code":code,"episode":str(episode),"language":"hi" if code.startswith("h") else "en",
            "title":report["title"],"description":report["description"],"tags":report.get("tags",[]),
            "thumbnail_sha256":sha,"video_sha256":report["video_sha256"],"thumbnail_size":[w,h],
            "ai_assisted":True,"containsSyntheticMedia":report.get("containsSyntheticMedia") is not False,"review":"automated; not a guarantee of monetization"}

def archive_and_load(service,parent,root,code,episode,report,thumb):
    from drive_handoff import create_folder,upload_file,download_media,download_json
    package=build_package(code,episode,report,thumb)
    folder=create_folder(service,parent,"Thumbnails and Descriptions")
    folder=create_folder(service,folder,code.upper()+"-"+str(episode))
    local=Path(root)/"approved_packaging"
    local.mkdir(exist_ok=True)
    metadata=local/"metadata.json"
    metadata.write_text(json.dumps(package,ensure_ascii=False,sort_keys=True,indent=2),encoding="utf-8")
    description=local/"description.txt"
    description.write_text(package["description"],encoding="utf-8")
    item=upload_file(service,folder,metadata)
    upload_file(service,folder,description)
    pic=upload_file(service,folder,thumb,name="thumbnail.jpg")
    saved=download_json(service,item["drive_id"])
    if saved!=package:raise RuntimeError("Drive metadata does not match approved package")
    verified=local/"thumbnail.jpg"
    download_media(service,pic["drive_id"],verified)
    if digest(verified)!=package["thumbnail_sha256"]:raise RuntimeError("Drive thumbnail checksum mismatch")
    print("Approved thumbnail and metadata: https://drive.google.com/drive/folders/"+folder,flush=True)
    return saved,verified,folder

def apply_thumbnail_after_processing(yt,video_id,visibility,thumb):
    from googleapiclient.http import MediaFileUpload
    for attempt in range(40):
        items=yt.videos().list(part="status,processingDetails",id=video_id).execute().get("items",[])
        if len(items)!=1 or items[0]["status"].get("privacyStatus")!=visibility:
            raise RuntimeError("Video visibility not confirmed")
        status=items[0]["status"].get("uploadStatus")
        state=items[0].get("processingDetails",{}).get("processingStatus")
        if state=="succeeded" and status=="processed":break
        if status in ("failed","rejected","deleted") or state in ("failed","terminated"):
            raise RuntimeError("Video processing failed")
        if attempt<39:time.sleep(15)
    else:raise RuntimeError("Video processing pending; resume existing upload without inserting again")
    response=yt.thumbnails().set(videoId=video_id,media_body=MediaFileUpload(str(thumb),mimetype="image/jpeg")).execute()
    if not response.get("items"):raise RuntimeError("Thumbnail acceptance not confirmed")
    return response
