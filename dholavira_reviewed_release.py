"""Stage and release only the explicitly reviewed, fingerprinted Dholavira video."""
import hashlib
import json
import os
from pathlib import Path
import re
import time

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
import captioning
import production_standards as standards
import shorts_upload
import youtube_packaging as package
import youtube_uploader as upload

PRODUCTION = "dholavira-20261211"
TITLE = {"en":"How an Ancient City Stored Water in the Rann of Kutch",
         "hi":"धोलावीरा में पानी कैसे जमा होता था? हड़प्पा के जल प्रबंधन की कहानी"}
BYTES = {"en":"1fa74ec7861a41f40aa77f3d008b154d44592a15353997e6b046331c172fb765",
         "hi":"8e98ea1ef06c773b170a439151a7afb5e1521eddc75efb5a5050855fe7c78559"}
CHANNEL = {"en":"UCXYxSiHSNiTv7ARKm3CXHLQ","hi":"UC_zLC-i_Bu5SykpVX8YKyJA"}


def one(root, name):
    paths=list(root.rglob(name))
    if len(paths)!=1 or paths[0].stat().st_size==0:
        raise ValueError("Expected one nonempty "+name)
    return paths[0]


def existing_release_client():
    """Refresh just the existing OAuth grant; never request ungranted scopes."""
    for key in ("YOUTUBE_CLIENT_ID","YOUTUBE_CLIENT_SECRET","YOUTUBE_REFRESH_TOKEN"):
        if not os.getenv(key):
            raise RuntimeError("Missing YouTube secret " + key)
    credentials=Credentials(token=None,refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],client_secret=os.environ["YOUTUBE_CLIENT_SECRET"])
    credentials.refresh(Request())
    granted=set(credentials.granted_scopes or ())
    if not granted.intersection({upload.CAPTION_SCOPE,"https://www.googleapis.com/auth/youtubepartner"}):
        raise RuntimeError("CAPTION_SCOPE_NOT_GRANTED: existing OAuth grant cannot complete reviewed release; no upload attempted")
    print("RELEASE_OAUTH_SCOPE_READY",flush=True)
    return build("youtube","v3",credentials=credentials,cache_discovery=False)


def verify_channel(api, lang):
    matches=api.channels().list(part="id,contentDetails",mine=True).execute().get("items",[])
    if len(matches)!=1 or matches[0]["id"]!=CHANNEL[lang] or os.getenv("EXPECTED_CHANNEL_ID")!=CHANNEL[lang]:
        raise RuntimeError("YouTube channel did not match the authorized destination")
    return matches[0]["contentDetails"]["relatedPlaylists"]["uploads"]


def channel_match(api, playlist, marker):
    """A complete recent-window read. Unmarked variants or duplicate markers stop."""
    found=[]
    token=None
    for _ in range(5):
        page=api.playlistItems().list(part="contentDetails",playlistId=playlist,
                                     maxResults=50,pageToken=token).execute()
        ids=[item["contentDetails"]["videoId"] for item in page.get("items",[])]
        if ids:
            items=api.videos().list(part="snippet,status",id=",".join(ids)).execute().get("items",[])
            for item in items:
                snippet=item["snippet"]
                desc=snippet.get("description","")
                title=snippet.get("title","")
                if marker in desc:
                    if snippet.get("title") not in TITLE.values():
                        raise RuntimeError("Existing episode marker has an unexpected title")
                    found.append(item)
                elif re.search(r"dholavira|धोलावीरा|धोलाविरा",title+" "+desc,re.I) or title in TITLE.values():
                    raise RuntimeError("Existing unmarked Dholavira candidate needs reconciliation")
        token=page.get("nextPageToken")
        if not token:
            break
    if len(found)>1:
        raise RuntimeError("Duplicate canonical YouTube marker")
    return found[0] if found else None


def readback(api, video, lang, marker, privacy=None):
    records=api.videos().list(part="snippet,status",id=video).execute().get("items",[])
    if len(records)!=1:
        raise RuntimeError("YouTube video readback failed")
    p=records[0]
    if p["snippet"].get("channelId")!=CHANNEL[lang] or marker not in p["snippet"].get("description",""):
        raise RuntimeError("Upload receipt channel or episode mismatch")
    if privacy and p["status"].get("privacyStatus")!=privacy:
        raise RuntimeError("YouTube readback visibility mismatch")
    return p


def main():
    if os.getenv("EXACT_EDITORIAL_APPROVAL")!="dholavira-dec11-reviewed-final":
        raise ValueError("Exact final review approval required")
    lang=os.environ["LANGUAGE"]
    root=Path("release-input")
    video=one(root,f"documentary_{lang}.mp4")
    if hashlib.sha256(video.read_bytes()).hexdigest()!=BYTES[lang]:
        raise ValueError("Video differs from the independently reviewed artifact")
    report=json.loads(one(root,"dholavira_full_review.json").read_text())
    if (report["publishing_enabled"] or report["editorial_status"]!="PENDING_FINAL_REVIEW"
            or report["visual_source"].get("original_editorial_schematics")!=9
            or not report["visual_source"].get("passes_source_mix_gate")):
        raise ValueError("Final renderer/source report did not match review")
    shots=json.loads(one(root,f"shot_plan_{lang}.json").read_text())["shots"]
    last=float(shots[-1]["end_seconds"])
    standards.validate_video(video,last,standards.policy(),require_mastered=True)
    srt=one(root,f"captions_{lang}.srt")
    captioning.validate_srt(srt,last)
    lengths=[sum(float(s["duration_seconds"]) for s in shots if s["source_scene"]==i) for i in range(9)]
    credits=json.loads(one(root,"media_credits.json").read_text())
    mark=f"YT-AUTO-EPISODE:{PRODUCTION}:{lang}"
    meta=package.safe_metadata(TITLE["en"],lang,package.chapters_from_durations(lengths),mark,credits)
    meta["title"]=TITLE[lang]
    api=existing_release_client()
    playlist=verify_channel(api,lang)
    record=channel_match(api,playlist,mark)
    if record is None:
        vid=upload.upload_private(api,video,TITLE[lang],meta["description"],metadata=meta)
        print("PRIVATE_CHECKPOINT",lang,vid,flush=True)
        record=readback(api,vid,lang,mark,"private")
    else:
        vid=record["id"]
    current=record["status"].get("privacyStatus")
    if current not in ("private","public"):
        raise RuntimeError("Unexpected visibility: refusing to change it")
    if current=="private":
        thumb=Path(f"dholavira-thumbnail-{lang}.jpg")
        package.render_thumbnail(one(root,"dholavira-original-schematic-01.png"),thumb,TITLE["en"],0,lang)
        result=api.thumbnails().set(videoId=vid,media_body=MediaFileUpload(str(thumb),mimetype="image/jpeg")).execute()
        if not result.get("items"):
            raise RuntimeError("YouTube did not accept the thumbnail")
        caption_name="English narration" if lang=="en" else "Hindi narration"
        tracks=api.captions().list(part="snippet",videoId=vid).execute().get("items",[])
        existing=[t for t in tracks if t["snippet"].get("language")==lang and t["snippet"].get("name")==caption_name]
        if len(existing)>1:
            raise RuntimeError("Duplicate captions")
        if not existing:
            cap=api.captions().insert(part="snippet",
                body={"snippet":{"videoId":vid,"language":lang,"name":caption_name,"isDraft":False}},
                media_body=MediaFileUpload(str(srt),mimetype="application/octet-stream")).execute()
            if not cap.get("id"):
                raise RuntimeError("YouTube did not accept captions")
        elif existing[0]["snippet"].get("isDraft"):
            raise RuntimeError("Captions still draft")
        for attempt in range(32):
            status=readback(api,vid,lang,mark,"private")["status"]
            state=status.get("uploadStatus")
            if state=="processed":
                break
            if state in ("failed","rejected","deleted") or attempt==31:
                raise RuntimeError("Private video did not process: "+str(state))
            time.sleep(15)
        api.videos().update(part="status",body={"id":vid,"status":{"privacyStatus":"public",
                             "selfDeclaredMadeForKids":False,"containsSyntheticMedia":True}}).execute()
    shorts_upload.wait_processed(api,vid)
    readback(api,vid,lang,mark,"public")
    print("VERIFIED_PUBLIC",lang,f"https://www.youtube.com/watch?v={vid}",flush=True)


if __name__=="__main__":
    main()
