"""Idempotent-ish private YouTube upload consumer for completed Drive episodes.

By default this workflow is DRY-RUN. Private uploads need explicit opt-in.
A stable episode marker in video descriptions lets recovery find prior uploads.
"""
import json
import os
import re
import tempfile
import time
import random
from pathlib import Path
from uuid import uuid4

from google.oauth2.credentials import Credentials
from googleapiclient.errors import HttpError
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
import youtube_packaging as package
from drive_handoff import (drive_client, download_media, pending_manifests,
                           update_manifest)

UPLOAD_SCOPE = "https://www.googleapis.com/auth/youtube.upload"
READ_SCOPE = "https://www.googleapis.com/auth/youtube.readonly"
CAPTION_SCOPE = "https://www.googleapis.com/auth/youtube.force-ssl"


def youtube_client():
    for key in ("YOUTUBE_CLIENT_ID","YOUTUBE_CLIENT_SECRET","YOUTUBE_REFRESH_TOKEN"):
        if not os.getenv(key):
            raise RuntimeError("Missing YouTube secret " + key)
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        scopes=[UPLOAD_SCOPE, READ_SCOPE]+([CAPTION_SCOPE]
               if (os.getenv("ENABLE_CAPTION_UPLOAD","false").lower()=="true"
                   or os.getenv("YOUTUBE_PLAYLIST_EN","")
                   or os.getenv("YOUTUBE_PLAYLIST_HI","")) else []),
    )
    return build("youtube","v3",credentials=creds,cache_discovery=False)


def existing_uploads(youtube):
    """Lookup our own channel's recent uploads for recovery after interrupted uploads."""
    channel = youtube.channels().list(part="contentDetails",mine=True).execute()
    channels = channel.get("items", [])
    if not channels:
        raise RuntimeError("YouTube OAuth account has no channel")
    playlist = channels[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    video_ids=[]
    token=None
    for _ in range(5):
        response = youtube.playlistItems().list(
            part="contentDetails",playlistId=playlist,maxResults=50,
            pageToken=token
        ).execute()
        video_ids += [x["contentDetails"]["videoId"] for x in response.get("items",[])
                      if "videoId" in x.get("contentDetails",{})]
        token=response.get("nextPageToken")
        if not token:break
    markers={}
    for i in range(0,len(video_ids),50):
        result=youtube.videos().list(part="snippet",id=",".join(video_ids[i:i+50])).execute()
        for video in result.get("items",[]):
            desc=video.get("snippet",{}).get("description","")
            for marker in re.findall(r"YT-AUTO-EPISODE:[A-Za-z0-9_-]+:(?:en|hi)",desc):
                markers[marker]=video["id"]
    return markers


def upload_private(youtube,path,title,description,metadata=None,*,privacy="private"):
    if privacy not in ("private","public"):
        raise ValueError("Unsupported upload visibility")
    metadata=metadata or {}
    tags=metadata.get("tags",[])
    if not isinstance(tags,list) or len(",".join(tags))>500:
        raise ValueError("Invalid YouTube tags")
    if len(title)>100 or len(description.encode("utf-8"))>4500:
        raise ValueError("Invalid title/description size")
    request=youtube.videos().insert(
        part="snippet,status",
        body={
            "snippet":{"title":title,"description":description,"tags":tags,
                       "categoryId":"27","defaultLanguage":"en" if "_en." in str(path) else "hi"},
            "status":{"privacyStatus":privacy,"selfDeclaredMadeForKids":False,
                      "containsSyntheticMedia":bool(metadata.get("containsSyntheticMedia",True))},
        },
        media_body=MediaFileUpload(str(path),mimetype="video/mp4",
                                  chunksize=8*1024*1024,resumable=True),
        notifySubscribers=False,
    )
    response=None
    attempts=0
    while response is None:
        try:
            _,response=request.next_chunk()
            attempts=0
        except (HttpError, OSError, TimeoutError) as error:
            status=getattr(getattr(error, "resp", None), "status", None)
            if isinstance(error,HttpError) and status not in (429,500,502,503,504):
                raise
            attempts+=1
            if attempts>=6:
                raise RuntimeError("YouTube resumable upload failed after retries") from error
            wait=min(60,2**attempts+random.random())
            print("YouTube transient upload failure, retry in",round(wait,1),"seconds",flush=True)
            time.sleep(wait)
    if not response.get("id"):
        raise RuntimeError("YouTube API returned no video ID")
    return response["id"]



def read_packaging(service,expected,lang,production_id):
    """Old READY manifests without packaging retain their legacy upload path."""
    item=expected.get("packaging_"+lang+".json")
    if not item:return None
    with tempfile.TemporaryDirectory() as td:
        path=Path(td)/item["name"]
        download_media(service,item["drive_id"],path)
        if path.stat().st_size!=int(item["size"]):
            raise RuntimeError("Incomplete Drive packaging download")
        value=json.loads(path.read_text(encoding="utf-8"))
    if value.get("privacyStatus")!="private" or value.get("language")!=lang:
        raise ValueError("Invalid or non-private packaging")
    titles=value.get("title_variants",[])
    if len(titles)!=3 or value.get("title")!=titles[0]:
        raise ValueError("Packaging must contain exactly three title candidates")
    value["description"]=package.replace_marker(value["description"],production_id,lang)
    if len(value["title"])>100 or len(value["description"].encode("utf-8"))>4500:
        raise ValueError("Metadata exceeds YouTube limit")
    if ("YT-AUTO-EPISODE:"+production_id+":"+lang) not in value["description"]:
        raise ValueError("Upload recovery marker missing from description")
    return value


def download_thumbnail(service, expected, lang, folder):
    name = f"thumbnail_{lang}_1.jpg"
    item = expected.get(name)
    if not item:
        return None
    path = folder / name
    download_media(service, item["drive_id"], path)
    if path.stat().st_size != int(item["size"]) or path.stat().st_size > 2_000_000:
        raise ValueError("Thumbnail missing or exceeds size limit")
    from PIL import Image
    with Image.open(path) as image:
        if image.format != "JPEG" or image.size != (1920, 1080):
            raise ValueError("Unexpected thumbnail format or size")
        image.verify()
    return path


def upload_thumbnail(youtube,service,expected,lang,video_id):
    with tempfile.TemporaryDirectory() as td:
        path = download_thumbnail(service, expected, lang, Path(td))
        if path is None:
            return False
        youtube.thumbnails().set(videoId=video_id,
            media_body=MediaFileUpload(str(path),mimetype="image/jpeg")).execute()
    return True


def upload_via_zernio(zernio, service, expected, lang, movie, title, desc, pack,
                     manifest, manifest_id):
    pending = manifest.setdefault("zernio_pending", {})
    attempt = pending.get(lang)
    if attempt and attempt["account"] != zernio.account:
        raise RuntimeError("Zernio account changed during an incomplete upload")
    if attempt and attempt.get("post_id"):
        post = zernio.get_post(attempt["post_id"])
    else:
        if attempt and time.time() - attempt["created"] >= 23 * 3600:
            raise RuntimeError("Zernio retry window expired; reconcile the upload before retrying")
        if attempt is None:
            thumbnail = download_thumbnail(service, expected, lang, movie.parent) if pack else None
            if pack and thumbnail is None:
                raise RuntimeError("Packaged thumbnail is missing")
            thumbnail_url = zernio.upload_media(thumbnail, "image/jpeg") if thumbnail else None
            video_url = zernio.upload_media(movie, "video/mp4")
            attempt = pending[lang] = {
                "account": zernio.account, "key": str(uuid4()), "created": time.time(),
                "video_url": video_url, "thumbnail_url": thumbnail_url,
            }
            manifest["status"] = "PARTIAL"
            update_manifest(service, manifest_id, manifest)
        post = zernio.submit(attempt["video_url"], attempt["thumbnail_url"], title, desc,
                             pack.get("tags", []) if pack else [], attempt["key"])
        post_id = post.get("_id")
        if post_id:
            attempt["post_id"] = post_id
            # The payload is no longer needed once the provider has a post ID.
            attempt.pop("video_url", None)
            attempt.pop("thumbnail_url", None)
            update_manifest(service, manifest_id, manifest)
    video_id = zernio.youtube_id(post)
    if not video_id:
        raise RuntimeError("Zernio has not confirmed a YouTube video ID; the next run will reconcile")
    return video_id


def upload_caption(youtube,service,expected,lang,video_id):
    name="captions_"+lang+".srt"
    item=expected.get(name)
    if not item:raise RuntimeError("Missing timed subtitle file")
    with tempfile.TemporaryDirectory() as td:
        path=Path(td)/name
        download_media(service,item["drive_id"],path)
        if path.stat().st_size!=int(item["size"]):
            raise RuntimeError("Incomplete subtitle download")
        caption_name=("English" if lang=="en" else "Hindi")+" narration (approximate)"
        # Interrupted manifest writes must not create duplicate caption tracks.
        existing=youtube.captions().list(part="snippet",videoId=video_id).execute()
        for track in existing.get("items",[]):
            snippet=track.get("snippet",{})
            if snippet.get("language")==lang and snippet.get("name")==caption_name:
                return track["id"]
        return youtube.captions().insert(
            part="snippet",
            body={"snippet":{"videoId":video_id,"language":lang,
                  "name":caption_name,
                  "isDraft":True}},
            media_body=MediaFileUpload(str(path),mimetype="application/octet-stream"),
        ).execute().get("id")

def add_to_playlist(youtube,video_id,playlist_id):
    """Check membership before inserting to avoid duplicate playlist entries."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,100}",playlist_id):
        raise ValueError("Invalid playlist ID")
    token=None
    for _ in range(25):
        result=youtube.playlistItems().list(
            part="contentDetails",playlistId=playlist_id,maxResults=50,
            pageToken=token).execute()
        for item in result.get("items",[]):
            if item.get("contentDetails",{}).get("videoId")==video_id:
                return {"already_present":True,"id":item.get("id")}
        token=result.get("nextPageToken")
        if not token:break
    return youtube.playlistItems().insert(part="snippet",
        body={"snippet":{"playlistId":playlist_id,
                         "resourceId":{"kind":"youtube#video","videoId":video_id}}}
        ).execute()


def process(service,youtube,folder,manifest_item,manifest,live=False,known=None,zernio=None):
    production_id=manifest["production_id"]
    if not re.fullmatch(r"[A-Za-z0-9_-]+",production_id):
        raise ValueError("Invalid production id")
    expected={x.get("name"):x for x in manifest.get("files",[])}
    for lang in ("en","hi"):
        if "documentary_"+lang+".mp4" not in expected:
            raise ValueError("Incomplete manifest: missing video " + lang)
    report=expected.get("render_report.json")
    if not report:
        raise ValueError("Missing editorial metadata")
    # We never automatically set a video public. Production is unreviewed.
    print("READY",production_id,"private_upload_enabled",live,flush=True)
    if not live:
        return {"production_id":production_id,"would_upload":[
            lang for lang in ("en","hi") if not manifest.get("youtube",{}).get(lang)
        ]}
    youtube_map=manifest.setdefault("youtube",{})
    caption_on=os.getenv("ENABLE_CAPTION_UPLOAD","false").lower()=="true"
    for lang in ("en","hi"):
        entry=youtube_map.get(lang)
        if entry and "id" not in entry:
            raise ValueError("Malformed YouTube upload checkpoint")
        pack=read_packaging(service,expected,lang,production_id)
        marker="YT-AUTO-EPISODE:"+production_id+":"+lang
        via_zernio = False
        if entry:
            video_id=entry["id"]
        elif marker in (known or {}):
            video_id=known[marker]
        else:
            pending = manifest.get("zernio_pending", {}).get(lang)
            if pending and zernio is None:
                raise RuntimeError("Episode has an unfinished Zernio upload; resume with Zernio")
            with tempfile.TemporaryDirectory() as temp:
                movie=Path(temp)/("documentary_"+lang+".mp4")
                if not pending:
                    download_media(service,expected[movie.name]["drive_id"],movie)
                    if movie.stat().st_size!=int(expected[movie.name]["size"]):
                        raise RuntimeError("Incomplete Drive download")
                topic=manifest.get("source",{}).get("research",{}).get("topic","Historical documentary")
                title=(pack["title"] if pack else topic+
                       (" | Hindi Documentary" if lang=="hi" else " | History Documentary"))
                desc=(pack["description"] if pack else
                      "Original history overview; artistic reconstruction, review before publishing.\n\n"+marker)
                if zernio:
                    video_id = upload_via_zernio(zernio, service, expected, lang, movie, title,
                                                 desc, pack, manifest, manifest_item["id"])
                    via_zernio = True
                else:
                    video_id=upload_private(youtube,movie,title,desc,metadata=pack)
        if not entry:
            entry=youtube_map[lang]={"id":video_id,"privacy":"private"}
            if via_zernio:
                entry["provider"] = "zernio"
                if pack:
                    entry["thumbnail_set"] = True
            manifest.get("zernio_pending", {}).pop(lang, None)
            manifest["status"]="PARTIAL"
            update_manifest(service,manifest_item["id"],manifest)
            print("Uploaded PRIVATE",lang,video_id,flush=True)

        # Persist each API effect independently: retry must NEVER re-upload MP4.
        if pack and not entry.get("thumbnail_set"):
            if not upload_thumbnail(youtube,service,expected,lang,video_id):
                raise RuntimeError("Packaged thumbnail is missing")
            entry["thumbnail_set"]=True
            update_manifest(service,manifest_item["id"],manifest)
            print("Applied custom thumbnail",lang,flush=True)
        if caption_on and not entry.get("caption_uploaded"):
            caption_id=upload_caption(youtube,service,expected,lang,video_id)
            entry["caption_uploaded"]=True
            entry["caption_id"]=caption_id
            update_manifest(service,manifest_item["id"],manifest)
            print("Uploaded draft caption track",lang,flush=True)
        playlist_id=os.getenv("YOUTUBE_PLAYLIST_"+lang.upper(),"").strip()
        if playlist_id and not entry.get("playlist_added"):
            item=add_to_playlist(youtube,video_id,playlist_id)
            entry["playlist_added"]=True
            entry["playlist_item_id"]=item.get("id")
            update_manifest(service,manifest_item["id"],manifest)
            print("Added video to curated playlist",lang,flush=True)
    # Confirm both IDs still exist and are PRIVATE before marking delivery complete.
    ids=[youtube_map[lang]["id"] for lang in ("en","hi")]
    data=youtube.videos().list(part="status",id=",".join(ids)).execute()
    states={item["id"]:item.get("status",{}).get("privacyStatus") for item in data.get("items",[])}
    expected_states={youtube_map[lang]["id"]:("public" if youtube_map[lang].get("public_test_verified") else "private") for lang in ("en","hi")}
    if any(states.get(video_id)!=expected_states[video_id] for video_id in ids):
        raise RuntimeError("YouTube upload visibility verification failed; refusing completed status")
    manifest["status"]="UPLOADED_MIXED" if "public" in expected_states.values() else "UPLOADED_PRIVATE"
    update_manifest(service,manifest_item["id"],manifest)
    return {"production_id":production_id,"youtube":youtube_map}


def main():
    service=drive_client()
    root=os.environ["GOOGLE_DRIVE_FOLDER_ID"]
    live=os.environ.get("ENABLE_PRIVATE_UPLOAD","false").lower()=="true"
    provider = os.getenv("YOUTUBE_UPLOAD_PROVIDER", "direct").strip().lower()
    if provider not in {"direct", "zernio"}:
        raise ValueError("YOUTUBE_UPLOAD_PROVIDER must be direct or zernio")
    zernio = None
    if live and provider == "zernio":
        from zernio_uploader import ZernioUploader
        zernio = ZernioUploader()
    youtube=youtube_client() if live else None
    known=existing_uploads(youtube) if live else {}
    only_id=os.getenv("ONLY_PRODUCTION_ID","").strip()
    if only_id and not re.fullmatch(r"[A-Za-z0-9_-]{1,120}",only_id):
        raise ValueError("Invalid ONLY_PRODUCTION_ID")
    all_results=[]
    found=0
    for folder,item,manifest in pending_manifests(service,root):
        if only_id and manifest.get("production_id")!=only_id:
            continue
        found+=1
        all_results.append(process(service,youtube,folder,item,manifest,live,known,zernio))
    if only_id and not found:
        raise RuntimeError("Completed production missing Drive READY manifest: "+only_id)
    print(json.dumps(all_results,indent=2))


if __name__=="__main__":
    main()
