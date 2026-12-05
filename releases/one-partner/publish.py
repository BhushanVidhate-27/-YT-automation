"""Publish only the two explicitly approved language editions of this episode."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time

from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google.auth.exceptions import RefreshError
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload
from PIL import Image
sys.path.insert(0,str(Path.cwd()))
from youtube_uploader import existing_uploads, youtube_client, upload_private

ROOT=Path("releases/one-partner")
DATA=json.loads(Path("ops/release-one-partner.json").read_text())
assert DATA["approval"]=="owner-approved-public-both-languages"
assert DATA["id"]=="one-partner-20261205" and dt.datetime.now(dt.timezone.utc).date().isoformat()==DATA["utc_day"]
assert set(DATA["editions"])=={"en","hi"}
WORK=Path(".staged-one-partner")
WORK.mkdir(exist_ok=True)
RECEIPTS=Path("one-partner-release-receipt.json")
d={}
def report():
    RECEIPTS.write_text(json.dumps(d,ensure_ascii=False,indent=2))
def sumsha(f):
    with f.open("rb") as p:return hashlib.file_digest(p,"sha256").hexdigest()
def existing_exact(yt, vid, ident, channel):
    videos=yt.videos().list(id=vid,part="snippet,status,processingDetails").execute().get("items",[])
    if len(videos)!=1:raise RuntimeError("No verified inventory match; do not re-upload")
    item=videos[0]
    assert item["snippet"]["channelId"]==channel and ident in item["snippet"]["description"].splitlines()
    assert item["status"]["privacyStatus"]=="public", "Recorded upload is not public; do not create another"
    return item
def outcome(exc):
    if isinstance(exc,HttpError):return f"HTTP_{exc.resp.status}"
    return type(exc).__name__
def comment_for(target, oauth, channel, vid, comment):
    try:
        reader=target.commentThreads().list(part="snippet",videoId=vid,maxResults=50,textFormat="plainText").execute()
    except HttpError:
        reader={}
    for item in reader.get("items",[]):
        c=item["snippet"]["topLevelComment"]
        x=c["snippet"]
        if (x.get("authorChannelId") or {}).get("value")==channel and (x.get("textOriginal") or x.get("textDisplay"))==comment:
            return {"posted":True,"id":c["id"],"source":"existing"}
    # Reuse only the OAuth grant already saved by the owner. No new scopes or login.
    auth=Credentials(None,refresh_token=oauth["REFRESH_TOKEN"],token_uri="https://oauth2.googleapis.com/token",
                     client_id=oauth["CLIENT_ID"],client_secret=oauth["CLIENT_SECRET"],scopes=None)
    try:
        auth.refresh(Request())
        writer=build("youtube","v3",credentials=auth,cache_discovery=False)
        owner=writer.channels().list(part="id",mine=True).execute().get("items",[])
        if len(owner)!=1 or owner[0]["id"]!=channel:return {"posted":False,"reason":"owner check unavailable"}
        result=writer.commentThreads().insert(part="snippet",body={"snippet":{"videoId":vid,
               "topLevelComment":{"snippet":{"textOriginal":comment}}}}).execute()
        c=(result.get("snippet") or {}).get("topLevelComment",{})
        if not c.get("id"):return {"posted":False,"reason":"no confirmed comment receipt"}
        return {"posted":True,"id":c["id"],"source":"posted"}
    except Exception as exc:
        return {"posted":False,"reason":outcome(exc)}

prepared={}
for lang in ("hi","en"):
    spec=DATA["editions"][lang]
    pieces=sorted((ROOT/lang).glob("*.part"))
    assert len(pieces)==spec["chunks"] and [p.stem for p in pieces]==[f"{i:03}" for i in range(len(pieces))]
    output=WORK/f"one_partner_{lang}.mp4"
    with output.open("wb") as w:
        for piece in pieces:
            with piece.open("rb") as r:shutil.copyfileobj(r,w)
    assert output.stat().st_size==spec["size"] and sumsha(output)==spec["sha256"]
    cover=ROOT/f"{lang}-cover.jpg"
    assert 5000<cover.stat().st_size<2_000_000 and sumsha(cover)==spec["cover"]
    with Image.open(cover) as im:assert im.format=="JPEG" and im.size==(1280,720)
    suffix={"en":"ENGLISH","hi":"HINDI"}[lang]
    oauth={k:os.environ[k+"_"+suffix] for k in ("CLIENT_ID","CLIENT_SECRET","REFRESH_TOKEN")}
    for k,v in oauth.items():os.environ["YOUTUBE_"+k]=v
    marker=f"YT-AUTO-EPISODE:{DATA['id']}:{lang}"
    channel=os.environ["CHANNEL_"+suffix]
    try:
        yt=youtube_client()
        owned=yt.channels().list(part="id,snippet",mine=True).execute().get("items",[])
        if len(owned)!=1 or owned[0]["id"]!=channel:
            d[lang]={"visibility":"not uploaded","reason":"channel identity mismatch"}
            report()
            print("ONE_PARTNER_BLOCKED "+lang+" channel identity mismatch",flush=True)
            continue
        seen=existing_uploads(yt).get(marker)
    except RefreshError as exc:
        reason="YouTube authorization expired or revoked" if "invalid_grant" in str(exc) else "YouTube credential refresh failed"
        d[lang]={"visibility":"not uploaded","reason":reason}
        report()
        print("ONE_PARTNER_BLOCKED "+lang+" "+reason,flush=True)
        continue
    except HttpError as exc:
        d[lang]={"visibility":"not uploaded","reason":outcome(exc)}
        report()
        print("ONE_PARTNER_BLOCKED "+lang+" "+outcome(exc),flush=True)
        continue
    prepared[lang]=(spec,output,cover,yt,channel,marker,seen,oauth)
    print("ONE_PARTNER_AUTHORIZED "+lang,flush=True)
assert len(prepared)>0, "Neither saved YouTube authorization worked; no videos uploaded"
assert len({v[4] for v in prepared.values()})==len(prepared)

for lang,(spec,m,cover,yt,channel,marker,seen,oauth) in prepared.items():
    if seen:
        existing_exact(yt,seen,marker,channel)
        vid=seen
    else:
        desc=spec["description"]+"\n\n"+marker
        vid=upload_private(yt,m,spec["title"],desc,
             {"tags":["stickman","prehistoric life","ancient history","human relationships"],
              "containsSyntheticMedia":True},privacy="public")
    d[lang]={"video_id":vid,"url":"https://www.youtube.com/watch?v="+vid,"visibility":"pending verification",
             "like_count":"not changeable by the Data API"}
    report()
    print(f"ONE_PARTNER_UPLOAD_RECEIPT {lang} {vid}",flush=True)
    try:
        ack=yt.thumbnails().set(videoId=vid,media_body=MediaFileUpload(str(cover),mimetype="image/jpeg")).execute()
        d[lang]["cover_accepted"]=bool(ack.get("items"))
    except HttpError as exc:
        d[lang]["cover_accepted"]=False
        d[lang]["cover_reason"]=outcome(exc)
    report()
for lang,(spec,_,cover,yt,channel,marker,_,oauth) in prepared.items():
    vid=d[lang]["video_id"]
    for j in range(50):
        row=existing_exact(yt,vid,marker,channel)
        d[lang]["visibility"]=row["status"]["privacyStatus"]
        processing=(row.get("processingDetails") or {}).get("processingStatus","unknown")
        d[lang]["processing"]=processing
        report()
        if processing in ("succeeded","failed","terminated"):break
        time.sleep(4)
    if processing=="succeeded":
        d[lang]["comment"]=comment_for(yt,oauth,channel,vid,spec["comment"])
        report()
    else:
        d[lang]["comment"]={"posted":False,"reason":"processing not complete"}
        report()
    print("ONE_PARTNER_VERIFIED "+lang+" "+json.dumps(d[lang],ensure_ascii=False),flush=True)
