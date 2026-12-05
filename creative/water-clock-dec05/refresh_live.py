from datetime import datetime,timezone
import base64, hashlib, json, os, sys, tempfile
from pathlib import Path
from PIL import Image
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload
sys.path.insert(0,str(Path.cwd()))
from youtube_uploader import youtube_client

marker=json.loads(Path("ops/water-clock-refresh-dec05.json").read_text())
if datetime.now(timezone.utc).date().isoformat()!="2026-12-05" or marker["action"]!="refresh-existing-only":
    raise SystemExit("Outside the one-time metadata update")
titles={"en":"How Did Ancient People Tell Time at Night?"}
canonical={"en":("dG60Dr21-ig","ENGLISH"),"hi":("Gphb9M8e4ys","HINDI")}
verified={}
with tempfile.TemporaryDirectory() as temp:
    for lang,(vid,suffix) in canonical.items():
        data=base64.b64decode(Path("creative/water-clock-dec05/fresh-cover-"+lang+".jpeg.b64").read_text().strip(),validate=True)
        digest=hashlib.sha256(data).hexdigest()
        if len(data)>2_000_000 or marker["covers"][lang]!=digest:
            raise SystemExit(f"{lang}: thumbnail validation failed")
        cover=Path(temp)/f"{lang}.jpg"
        cover.write_bytes(data)
        with Image.open(cover) as im:
            if im.format!="JPEG" or im.size!=(1280,720):raise SystemExit(f"{lang}: invalid cover")
            im.verify()
        for var in ("CLIENT_ID","CLIENT_SECRET","REFRESH_TOKEN"):
            os.environ["YOUTUBE_"+var]=os.environ[var+"_"+suffix]
        yt=youtube_client()
        rows=yt.channels().list(part="id",mine=True).execute()["items"]
        if len(rows)!=1 or rows[0]["id"]!=os.environ["CHANNEL_"+suffix]:
            raise SystemExit(f"{lang}: channel mismatch")
        def read():
            items=yt.videos().list(part="snippet,status,contentDetails",id=vid).execute()["items"]
            if len(items)!=1:
                raise SystemExit(f"{lang}: canonical video not found")
            row=items[0]
            if row["snippet"]["channelId"]!=rows[0]["id"] or ("YT-AUTO-EPISODE:water-clock-dec05:"+lang) not in row["snippet"]["description"].splitlines() or row["status"]["privacyStatus"]!="public":
                raise SystemExit(f"{lang}: canonical video mismatch")
            return row
        row=read()
        result=yt.thumbnails().set(videoId=vid,media_body=MediaFileUpload(str(cover),mimetype="image/jpeg")).execute()
        if not result.get("items"):raise SystemExit(f"{lang}: no new thumbnail receipt")
        row=read()
        if not row.get("contentDetails",{}).get("hasCustomThumbnail"):raise SystemExit(f"{lang}: no verified custom thumbnail")
        print(f"THUMBNAIL_REPLACED {lang} {vid} {digest}",flush=True)
        if lang in titles and row["snippet"]["title"]!=titles[lang]:
            sn=row["snippet"]
            body={key:sn[key] for key in ("description","categoryId","tags","defaultLanguage","defaultAudioLanguage") if key in sn}
            body["title"]=titles[lang]
            try:
                yt.videos().update(part="snippet",body={"id":vid,"snippet":body}).execute()
            except HttpError as ex:
                if ex.resp.status not in (401,403):raise
                print(f"TITLE_PERMISSION_DENIED {lang} {vid} HTTP {ex.resp.status}",flush=True)
            else:
                if read()["snippet"]["title"]!=titles[lang]:raise SystemExit("Updated title did not verify")
                print(f"TITLE_UPDATED {lang} {vid} {titles[lang]}",flush=True)
