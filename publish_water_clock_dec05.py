"""Publish these never-uploaded, reviewed water-clock longs only within the agreed window."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time

from PIL import Image
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError
from youtube_uploader import youtube_client, existing_uploads, upload_private

STORY=Path("creative/water-clock-dec05/story.json")
BRIEF=json.loads(STORY.read_text())
RELEASE=json.loads(Path("ops/water-clock-publish-dec05.json").read_text())
SCOPE="water-clock-dec05"
COVER={}
DESC={
    "en":"How do you tell time when the sundial goes dark? Follow a single drop through an ancient Egyptian water clock, then see why winter nights needed a different scale. Original illustrated reconstruction.",
    "hi":"धूपघड़ी अँधेरे में काम नहीं करती। फिर पुराने मिस्र में रात का समय कैसे पता चलता था? एक बूँद के साथ जलघड़ी के भीतर चलिए और समझिए कि सर्दी की रात के लिए अलग निशान क्यों ज़रूरी थे। मूल चित्रों पर आधारित पुनर्निर्माण।",
}


def marker(lang):
    return f"YT-AUTO-EPISODE:{SCOPE}:{lang}"


def sha(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda:f.read(2**20),b""):
            h.update(block)
    return h.hexdigest()


def preflight():
    now=datetime.now(timezone.utc)
    start=datetime(2026,12,5,0,36,tzinfo=timezone.utc)
    approval=RELEASE.get("approval")
    if RELEASE.get("day")!="2026-12-05":
        raise RuntimeError("Wrong release day.")
    if approval=="reviewed-water-clock-bilingual":
        if not start<=now<start+timedelta(minutes=44):
            raise RuntimeError("Outside the original morning release window.")
    elif approval=="owner-directed-after-preview":
        amended=datetime(2026,12,5,4,0,tzinfo=timezone.utc)
        if not amended<=now<amended+timedelta(hours=1) or RELEASE.get("build_run")!="47451281420":
            raise RuntimeError("Outside the one-time owner-directed release scope.")
    else:
        raise RuntimeError("No recognized release approval.")
    assets={}
    for lang,voice in (("en","Charon"),("hi","Kore")):
        folder=Path("water-input-"+lang)
        movie=folder/f"water_clock_{lang}.mp4"
        cover=folder/f"cover_{lang}.jpg"
        report=json.loads((folder/f"report_{lang}.json").read_text())
        if (report["script_sha256"]!=sha(STORY) or report["voice"]!=voice
                or report["provider"]!="Google Gemini TTS" or not 120<=report["duration"]<=270
                or len(report["cut_times"])!=24 or report["source_urls"]!=BRIEF["sources"]
                or sha(movie)!=report["media_sha256"] or sha(cover)!=RELEASE["thumb_sha256"][lang]
                or sha(movie)!=RELEASE["media_sha256"][lang]):
            raise RuntimeError(f"{lang}: validation or review digest mismatch")
        with Image.open(cover) as im:
            if im.format!="JPEG" or im.size!=(1280,720):
                raise RuntimeError(f"{lang}: custom cover invalid")
            im.verify()
        assets[lang]=(movie,cover)
    return assets


def client(lang):
    suffix={"EN":"ENGLISH","HI":"HINDI"}[lang.upper()]
    expected=os.environ.get("CHANNEL_"+suffix,"")
    if not re.fullmatch(r"UC[A-Za-z0-9_-]{22}",expected):
        raise RuntimeError(f"{lang}: verified target channel is not configured")
    for var in ("CLIENT_ID","CLIENT_SECRET","REFRESH_TOKEN"):
        os.environ["YOUTUBE_"+var]=os.environ[var+"_"+suffix]
    yt=youtube_client()
    channels=yt.channels().list(part="id,snippet",mine=True).execute().get("items",[])
    if len(channels)!=1 or channels[0]["id"]!=expected:
        raise RuntimeError(f"{lang}: credential/channel mismatch")
    return yt,channels[0]


def read(yt,vid,lang,channel):
    entries=yt.videos().list(part="snippet,status,processingDetails,contentDetails",id=vid).execute().get("items",[])
    if len(entries)!=1 or entries[0]["snippet"]["channelId"]!=channel["id"] or marker(lang) not in entries[0]["snippet"]["description"].splitlines():
        raise RuntimeError(f"{lang}: cannot reconcile existing canonical water-clock video")
    return entries[0]


def go():
    assets=preflight()
    channels={lang:client(lang) for lang in ("en","hi")}
    if channels["en"][1]["id"]==channels["hi"][1]["id"]:
        raise RuntimeError("Both languages resolve to one channel")
    known={lang:existing_uploads(yt).get(marker(lang)) for lang,(yt,_) in channels.items()}
    for lang,vid in known.items():
        if vid and read(*[channels[lang][0],vid,lang,channels[lang][1]])["status"]["privacyStatus"]!="public":
            raise RuntimeError(f"{lang}: existing non-public video requires an authorized Studio change; no duplicate insert")
    receipt={}
    path=Path("water-clock-public-receipt.json")
    # Insert only if no canonical upload already exists. Never repeat a whole
    # workflow after an ambiguous insert without reconciling channel inventory.
    for lang,(yt,channel) in channels.items():
        movie,_=assets[lang]
        vid=known[lang]
        if not vid:
            description=DESC[lang]+"\n\nSources:\n"+"\n".join(BRIEF["sources"])+"\n\n"+marker(lang)
            if RELEASE.get("approval")=="owner-directed-after-preview":
                note={
                    "en":"Visual correction (0:45): The illustration shows water spilling over the rim. The actual clock drained through a small hole near the base, as described in the narration.",
                    "hi":"चित्र में सुधार (0:49): पानी किनारे से बहता दिखाया गया है। असली जलघड़ी में, जैसा वर्णन में बताया गया है, पानी तली के पास बने छोटे छेद से निकलता था।",
                }
                description=note[lang]+"\n\n"+description
            vid=upload_private(yt,movie,BRIEF["title"][lang],description,
                         {"containsSyntheticMedia":True,"tags":["water clock","ancient Egypt","history"]},privacy="public")
        receipt[lang]={"id":vid,"channel":channel["snippet"]["title"],"thumbnail":False,"privacy":"unverified"}
        path.write_text(json.dumps(receipt,ensure_ascii=False,indent=2))
        print(f"Canonical receipt {lang}: {vid}",flush=True)
    for lang,(yt,channel) in channels.items():
        vid=receipt[lang]["id"]
        for i in range(34):
            row=read(yt,vid,lang,channel)
            proc=row.get("processingDetails",{}).get("processingStatus")
            if proc=="succeeded":
                break
            if proc in ("failed","terminated") or row["status"].get("uploadStatus") in ("failed","deleted","rejected"):
                raise RuntimeError(f"{lang}: YouTube processing failed")
            time.sleep(5)
        else:
            raise RuntimeError(f"{lang}: YouTube processing not yet verified; use existing receipt")
        if not row.get("contentDetails",{}).get("hasCustomThumbnail"):
            result=yt.thumbnails().set(videoId=vid,media_body=MediaFileUpload(str(assets[lang][1]),mimetype="image/jpeg")).execute()
            if not result.get("items"):
                raise RuntimeError(f"{lang}: YouTube did not return a cover receipt")
        for i in range(12):
            row=read(yt,vid,lang,channel)
            if row["status"]["privacyStatus"]=="public" and row.get("contentDetails",{}).get("hasCustomThumbnail") is True:
                break
            time.sleep(5)
        else:
            raise RuntimeError(f"{lang}: no verified public and custom-cover status")
        receipt[lang].update(privacy="public",thumbnail=True,url="https://www.youtube.com/watch?v="+vid)
        path.write_text(json.dumps(receipt,ensure_ascii=False,indent=2))
        print(f"Verified public {lang}: {receipt[lang]['url']}",flush=True)


if __name__=="__main__":
    try:
        go()
    except HttpError as exc:
        print(f"YouTube HTTP {exc.resp.status}: {exc.error_details}",file=sys.stderr)
        raise SystemExit(1) from None
