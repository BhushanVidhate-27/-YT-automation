"""One authorized bilingual release; stage privately and never use a default thumbnail."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time

import requests
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError

EPISODE = "roman-bath-hypocaust-20261204"
SOURCES = "\nhttps://www.english-heritage.org.uk/learn/story-of-england/romans/roman-bathing\nhttps://www.romanbaths.co.uk/news/how-people-aquae-sulis-kept-warm"
SPECS = {
    "hi": ("HINDI", "रोमन स्नानघर में फ़र्श गरम कैसे होता था?",
           "कमरे में आग नहीं थी, फिर भी फ़र्श गरम था। जानिए रोमन स्नानघरों में फ़र्श के नीचे गरम हवा कैसे चलती थी।",
           "Kore", "553ad88ea3becacdc7687d2336c245ccd1228647f0c1f5b862d08997d1d2e095"),
    "en": ("ENGLISH", "How Did Romans Heat Their Bath Floors?",
           "The floor was warm, but there was no fire in the room. Here's how Roman baths sent hot air beneath the tiles.",
           "Charon", "398560d6f9a2e25fa1a839fa87005a9f9c415bebbe421ea8a1f87e43a7662af9"),
}
PARTS = "snippet,status,processingDetails,contentDetails"
REPORT = Path("release-receipts.json")


def mark(lang):
    return f"YT-AUTO-EPISODE:{EPISODE}:{lang}"


def clients():
    result = {}
    confirmed = set()
    for lang, (env, *_) in SPECS.items():
        expected = os.getenv(f"CHANNEL_ID_{env}", "")
        if not re.fullmatch(r"UC[A-Za-z0-9_-]{22}", expected) or expected in confirmed:
            raise ValueError(f"{lang}: missing or duplicate expected channel ID")
        credentials = {p.lower(): os.getenv(f"{p}_{env}", "")
                       for p in ("CLIENT_ID", "CLIENT_SECRET", "REFRESH_TOKEN")}
        if not all(credentials.values()):
            raise ValueError(f"{lang}: incomplete channel credentials")
        response = requests.post("https://oauth2.googleapis.com/token",
                                 data={**credentials, "grant_type": "refresh_token"}, timeout=20)
        if not response.ok:
            raise RuntimeError(f"{lang}: token refresh HTTP {response.status_code}")
        payload = response.json()
        yt = build("youtube","v3",credentials=Credentials(payload["access_token"]),cache_discovery=False)
        channel = yt.channels().list(part="id,snippet,contentDetails",mine=True).execute().get("items", [])
        if len(channel) != 1 or channel[0]["id"] != expected:
            raise RuntimeError(f"{lang}: channel identity did not match")
        authorized = set(payload.get("scope", "").split())
        can_publish = not authorized or bool(authorized & {
            "https://www.googleapis.com/auth/youtube",
            "https://www.googleapis.com/auth/youtube.force-ssl",
            "https://www.googleapis.com/auth/youtubepartner"})
        result[lang] = (yt,channel[0],can_publish)
        confirmed.add(expected)
    return result


def recent_existing(yt, channel, lang):
    uploads = channel["contentDetails"]["relatedPlaylists"]["uploads"]
    ids=[]; next_page=None
    for _ in range(5):
        data=yt.playlistItems().list(part="contentDetails",playlistId=uploads,maxResults=50,pageToken=next_page).execute()
        ids.extend(x["contentDetails"]["videoId"] for x in data.get("items",[]))
        next_page=data.get("nextPageToken")
        if not next_page:
            break
    marked=[]
    for j in range(0,len(ids),50):
        rows=yt.videos().list(part="snippet",id=",".join(ids[j:j+50])).execute().get("items",[])
        marked.extend(x["id"] for x in rows if mark(lang) in x["snippet"]["description"].splitlines())
    if len(set(marked))>1:
        raise RuntimeError(f"{lang}: multiple prior videos carry the same release marker")
    return next(iter(marked),None)


def get_video(yt, identifier, channel, lang):
    rows=yt.videos().list(part=PARTS,id=identifier).execute().get("items",[])
    if (len(rows)!=1 or rows[0]["snippet"]["channelId"]!=channel["id"]
            or mark(lang) not in rows[0]["snippet"]["description"].splitlines()):
        raise RuntimeError(f"{lang}: could not verify canonical video and release marker")
    return rows[0]


def upload(yt, video, title, description, lang):
    request = yt.videos().insert(part="snippet,status",notifySubscribers=False,body={
        "snippet":{"title":title,"description":description,"categoryId":"27",
                   "defaultLanguage":lang,"defaultAudioLanguage":lang},
        "status":{"privacyStatus":"private","selfDeclaredMadeForKids":False,"containsSyntheticMedia":True}},
        media_body=MediaFileUpload(str(video),mimetype="video/mp4",chunksize=8*1024*1024,resumable=True))
    result=None
    while result is None:
        _,result=request.next_chunk(num_retries=2)
    return result["id"]


def checked_files():
    result={}
    notes={}
    for lang,(_,_,_,voice,digest) in SPECS.items():
        folder=Path(f"input-{lang}")
        (video,)=folder.glob("*.mp4")
        thumb=Path(f"creative/roman-bath-release/cover_{lang}.jpg")
        report=json.loads((folder/"report.json").read_text())
        data=report["voice_report"]
        if (not 12<=report["duration"]<=60 or data["provider"]!="Google Gemini TTS"
                or data["voice"]!=voice or data["model"]!="gemini-3.8-flash-tts"
                or hashlib.sha256(thumb.read_bytes()).hexdigest()!=digest or video.stat().st_size<10000):
            raise ValueError(f"{lang}: approved assets/voice failed verification")
        notes[lang]=report
        result[lang]=(video,thumb)
    if any(a["sources"]!=b["sources"] for a,b in zip(notes["hi"]["beats"],notes["en"]["beats"])) or len(notes["hi"]["beats"])!=4 or len(notes["en"]["beats"])!=4:
        raise ValueError("Visual beat sources not aligned")
    return result


def main(publish):
    assets=checked_files()
    services=clients()
    ids={lang:recent_existing(yt,ch,lang) for lang,(yt,ch,_) in services.items()}
    receipt={}
    for lang,(yt,ch,_) in services.items():
        video,thumb=assets[lang]
        _,title,description,voice,digest=SPECS[lang]
        identifier=ids[lang] or upload(yt,video,title,description+"\n\n"+SOURCES+"\n\n#Shorts\n"+mark(lang),lang)
        print(f"Staged {lang}: {identifier}",flush=True)
        receipt[lang]={"id":identifier,"channel_title":ch["snippet"]["title"],"channel_id":ch["id"],"voice":voice}
        REPORT.write_text(json.dumps(receipt,indent=2))
    for lang,(yt,ch,_) in services.items():
        identifier=receipt[lang]["id"]
        for j in range(36):
            row=get_video(yt,identifier,ch,lang)
            ps=row.get("processingDetails",{}).get("processingStatus")
            if ps=="succeeded":
                break
            if ps in ("failed","terminated") or row["status"].get("uploadStatus") in ("failed","rejected","deleted"):
                raise RuntimeError(f"{lang}: YouTube did not process upload: {ps}")
            time.sleep(5)
        else:
            raise RuntimeError(f"{lang}: timeout waiting for YouTube processing")
        response=yt.thumbnails().set(videoId=identifier,media_body=MediaFileUpload(str(assets[lang][1]),mimetype="image/jpeg")).execute()
        if not response.get("items"):
            raise RuntimeError(f"{lang}: no custom thumbnail receipt")
        for j in range(9):
            row=get_video(yt,identifier,ch,lang)
            if row.get("contentDetails",{}).get("hasCustomThumbnail") is True:
                break
            time.sleep(5)
        else:
            raise RuntimeError(f"{lang}: YouTube did not confirm the custom thumbnail")
        receipt[lang].update(custom_thumbnail=True,privacy=row["status"]["privacyStatus"])
        REPORT.write_text(json.dumps(receipt,indent=2))
    if publish:
        if not all(can_publish for _,_,can_publish in services.values()):
            raise RuntimeError("Both covers are verified, but an account lacks public-visibility update permission.")
        for lang,(yt,ch,_) in services.items():
            v=receipt[lang]
            row=get_video(yt,v["id"],ch,lang)
            status=row["status"]
            if status["privacyStatus"]!="public":
                kept={k:status[k] for k in ("license","embeddable","publicStatsViewable","selfDeclaredMadeForKids","containsSyntheticMedia") if k in status}
                yt.videos().update(part="status",body={"id":v["id"],"status":{**kept,"privacyStatus":"public"}}).execute()
            row=get_video(yt,v["id"],ch,lang)
            if row["status"]["privacyStatus"]!="public" or row.get("contentDetails",{}).get("hasCustomThumbnail") is not True:
                raise RuntimeError(f"{lang}: could not verify public video with the cover")
            v["privacy"]="public"
            REPORT.write_text(json.dumps(receipt,indent=2))
            print(f"Published and verified {lang}: https://www.youtube.com/shorts/{v['id']}",flush=True)


if __name__=="__main__":
    try:
        main("--publish" in sys.argv)
    except HttpError as exc:
        detail=exc.error_details
        print(f"YouTube HTTP {exc.resp.status}: {detail}",file=sys.stderr)
        raise SystemExit(1) from None
