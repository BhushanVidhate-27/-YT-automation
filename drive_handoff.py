"""Google Drive handoff for two-stage documentary production.

A READY manifest is uploaded *last*. Uploader only consumes complete items.
All Drive items are owned by the user's OAuth account (not a service account).
"""
import io
import json
import os
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload, MediaIoBaseUpload

DRIVE_SCOPE = "https://www.googleapis.com/auth/drive"


def drive_client():
    for key in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_DRIVE_REFRESH_TOKEN",
                "GOOGLE_DRIVE_FOLDER_ID"):
        if not os.getenv(key):
            raise RuntimeError("Drive configuration missing: " + key)
    creds = Credentials(
        token=None,
        refresh_token=os.environ["GOOGLE_DRIVE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["GOOGLE_CLIENT_ID"],
        client_secret=os.environ["GOOGLE_CLIENT_SECRET"],
        scopes=[DRIVE_SCOPE],
    )
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def escape_query(value):
    return value.replace("\\", "\\\\").replace("'", "\\'")


def list_children(service, parent, name=None):
    query = "'" + escape_query(parent) + "' in parents and trashed = false"
    if name is not None:
        query += " and name = '" + escape_query(name) + "'"
    items = []
    token = None
    while True:
        data = service.files().list(
            q=query, fields="nextPageToken,files(id,name,mimeType,size,description)",
            pageSize=100, pageToken=token,
        ).execute()
        items.extend(data.get("files", []))
        token = data.get("nextPageToken")
        if not token:
            break
    return items


def create_folder(service, parent, name):
    matches = [x for x in list_children(service,parent,name)
               if x.get("mimeType") == "application/vnd.google-apps.folder"]
    if matches:
        return matches[0]["id"]
    item = service.files().create(
        body={"name":name,"parents":[parent],
              "mimeType":"application/vnd.google-apps.folder"},
        fields="id",
    ).execute()
    return item["id"]


def upload_file(service, folder_id, source, name=None):
    path = Path(source)
    name = name or path.name
    if not path.exists() or not path.is_file() or path.stat().st_size == 0:
        raise RuntimeError("Missing or empty production artifact: " + str(path))
    if path.suffix==".mp4" and path.stat().st_size<50000:
        raise RuntimeError("Video is unexpectedly small: "+str(path))
    if path.suffix==".json":
        json.loads(path.read_text(encoding="utf-8"))
    matches = list_children(service, folder_id, name)
    if matches:
        # Retry after an interrupted upload: reuse only a fully sized existing file.
        matching=[item for item in matches if int(item.get("size",0))==path.stat().st_size]
        if len(matches)==1 and len(matching)==1:
            return {"name":name,"drive_id":matching[0]["id"],"size":path.stat().st_size}
        raise RuntimeError("Existing Drive artifact has different size or duplicates: "+name)
    mime = ("video/mp4" if path.suffix == ".mp4"
            else "image/jpeg" if path.suffix == ".jpg"
            else "image/png" if path.suffix == ".png"
            else "image/webp" if path.suffix == ".webp"
            else "application/octet-stream" if path.suffix == ".bin"
            else "text/plain" if path.suffix == ".srt" else "application/json")
    response = service.files().create(
        body={"name":name,"parents":[folder_id]},
        media_body=MediaFileUpload(str(path), mimetype=mime, resumable=True),
        fields="id,name,size",
    ).execute()
    if int(response.get("size",0)) != path.stat().st_size:
        raise RuntimeError("Drive upload size mismatch: " + name)
    return {"name":name,"drive_id":response["id"],"size":path.stat().st_size}


def upload_ready(output, production_id, source_info=None):
    if not production_id or not all(c.isalnum() or c in "_-" for c in production_id):
        raise ValueError("Unsafe production id")
    output = Path(output)
    service = drive_client()
    root = os.environ["GOOGLE_DRIVE_FOLDER_ID"]
    folder_id = create_folder(service, root, "episode_"+production_id)
    # Idempotent no-op for a complete already uploaded episode.
    manifests = list_children(service,folder_id,"READY.json")
    if manifests:
        return {"folder_id":folder_id,"already_ready":True}
    required = ["documentary_en.mp4","documentary_hi.mp4","script.json",
                "render_report.json","scene_plan.json","quality_report.json",
                "captions_en.srt","captions_hi.srt","media_credits.json",
                "script_audit.json","narration_plan_en.json",
                "narration_plan_hi.json","audio_master_report.json",
                "packaging_en.json","packaging_hi.json"]
    required += ["thumbnail_%s_%d.jpg" % (lang,i)
                 for lang in ("en","hi") for i in (1,2,3)]
    for fname in required:
        if not (output/fname).exists():
            raise RuntimeError("Episode is incomplete: missing " + fname)
    uploads = [upload_file(service,folder_id,output/fname) for fname in required]
    manifest = {
        "version":1,"status":"READY","production_id":production_id,
        "files":uploads,"source":source_info or {},
        "editorial_reviewed":False,"licensing_reviewed":False,
        "youtube":{},
    }
    payload = json.dumps(manifest,ensure_ascii=False,indent=2).encode()
    body = service.files().create(
        body={"name":"READY.json","parents":[folder_id]},
        media_body=MediaIoBaseUpload(io.BytesIO(payload),mimetype="application/json",
                                    resumable=False),fields="id,size",
    ).execute()
    if int(body.get("size",0)) != len(payload):
        raise RuntimeError("READY manifest mismatch")
    return {"folder_id":folder_id,"manifest_id":body["id"],"files":uploads}


def download_json(service, item_id):
    raw = io.BytesIO()
    request = service.files().get_media(fileId=item_id)
    downloader = MediaIoBaseDownload(raw,request)
    done = False
    while not done:
        _,done = downloader.next_chunk()
    return json.loads(raw.getvalue().decode())


def download_media(service, item_id, destination):
    destination = Path(destination)
    with destination.open("wb") as out:
        request = service.files().get_media(fileId=item_id)
        downloader = MediaIoBaseDownload(out,request,chunksize=1024*1024*8)
        done = False
        while not done:
            _,done = downloader.next_chunk()
    return destination


def update_manifest(service, item_id, manifest):
    payload = json.dumps(manifest,ensure_ascii=False,indent=2).encode()
    return service.files().update(
        fileId=item_id,
        media_body=MediaIoBaseUpload(io.BytesIO(payload),mimetype="application/json"),
        fields="id",
    ).execute()


def pending_manifests(service, root):
    for folder in list_children(service,root):
        if folder.get("mimeType") != "application/vnd.google-apps.folder":
            continue
        if not folder["name"].startswith("episode_"):
            continue
        for item in list_children(service,folder["id"],"READY.json"):
            manifest = download_json(service,item["id"])
            if manifest.get("version")==1 and manifest.get("status") in ("READY","PARTIAL"):
                yield folder,item,manifest


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--production-id",required=True)
    parser.add_argument("--output",default="output")
    args = parser.parse_args()
    source_path = Path(args.output)/"discovery.json"
    source = json.loads(source_path.read_text()) if source_path.exists() else {}
    print(json.dumps(upload_ready(args.output,args.production_id,source),indent=2))


if __name__ == "__main__":
    main()
