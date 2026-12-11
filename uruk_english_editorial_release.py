"""Publish only the reviewed, fingerprinted original English Uruk editorial Short."""
import json
from fractions import Fraction
import os
from pathlib import Path
import re

from googleapiclient.http import MediaFileUpload
from PIL import Image
import dholavira_reviewed_release as locked
import production_standards as standards
import shorts_upload
import youtube_uploader as upload
from uruk_english_editorial import SOURCES, digest

TITLE = "How Uruk Helped Invent City Life in Ancient Mesopotamia #Shorts"
MARK = "YT-AUTO-EPISODE:shorts-48699071580:en"


def matched(api, playlist):
    found=[]
    token=None
    for _ in range(5):
        page=api.playlistItems().list(part="contentDetails",playlistId=playlist,
                                      maxResults=50,pageToken=token).execute()
        ids=[item["contentDetails"]["videoId"] for item in page.get("items",[])]
        if ids:
            for row in api.videos().list(part="snippet,status",id=",".join(ids)).execute().get("items",[]):
                snippet=row["snippet"]
                description=snippet.get("description","")
                title=snippet.get("title","")
                if MARK in description:
                    if snippet.get("channelId")!=locked.CHANNEL["en"]:
                        raise RuntimeError("Uruk receipt belongs to a different channel")
                    found.append(row)
                elif re.search(r"\buruk\b",title+" "+description,re.I):
                    raise RuntimeError("Existing similar Uruk video must be reconciled before release")
        token=page.get("nextPageToken")
        if not token:
            break
    if len(found)>1:
        raise RuntimeError("Duplicate canonical Uruk marker")
    return found[0] if found else None


def validate_vertical(media):
    videos=[s for s in media["streams"] if s["codec_type"]=="video"]
    audios=[s for s in media["streams"] if s["codec_type"]=="audio"]
    if len(videos)!=1 or len(audios)!=1:
        raise ValueError("The reviewed Short needs one video and one audio stream")
    video,audio=videos[0],audios[0]
    if ((video.get("width"),video.get("height"))!=(720,1280)
            or video.get("codec_name")!="h264" or video.get("pix_fmt")!="yuv420p"
            or not 23.8 <= float(Fraction(video["avg_frame_rate"])) <= 24.2
            or audio.get("codec_name")!="aac" or str(audio.get("sample_rate"))!="48000"
            or abs(float(media["format"]["duration"])-40)>0.25):
        raise ValueError("Vertical Shorts media contract did not match the reviewed cut")


def main():
    if os.getenv("URUK_FINAL_REVIEW")!="verified-english-editorial":
        raise ValueError("Exact English editorial review required")
    root=Path("uruk-input")
    video=locked.one(root,"uruk_english_review.mp4")
    report=json.loads(locked.one(root,"uruk_review.json").read_text())
    if (report["episode"]!="48699071580" or report["catalog"]!="pdf-ancient-topic-08"
            or report["language"]!="en" or report["publish"] or report["sources"]!=SOURCES
            or report["visuals"]!={"original_editorial_illustrations":8,"generated_reference_images":0}
            or len(set(report["audio_sha256"]))!=8
            or digest(video)!=os.environ["APPROVED_URUK_SHA256"]
            or report["video_sha256"]!=os.environ["APPROVED_URUK_SHA256"]):
        raise ValueError("Input is not the exact reviewed same-episode Short")
    validate_vertical(standards.ffprobe(video))
    thumb=Path("uruk-editorial.jpg")
    with Image.open(locked.one(root,"uruk_card_0.png")) as artwork:
        artwork.convert("RGB").save(thumb,"JPEG",quality=90)
    credit="\n".join(SOURCES)
    description=("What was it like when a settlement became one of the earliest great cities? "
        "Explore Uruk's mud-brick buildings, specialized work, and clay records. The diagrams are "
        "original educational illustrations, not reconstructions.\n\nSources:\n"+credit+"\n\n"+MARK)
    api=upload.youtube_client()
    playlist=locked.verify_channel(api,"en")
    record=matched(api,playlist)
    if record:
        if record["status"].get("privacyStatus")!="public":
            raise RuntimeError("A non-public Uruk checkpoint exists; no duplicate will be uploaded")
        vid=record["id"]
    else:
        named=Path("uruk_en.mp4")
        os.link(video,named)
        vid=upload.upload_private(api,named,TITLE,description,metadata={"tags":["Uruk","ancient Mesopotamia","ancient cities"],
                          "containsSyntheticMedia":True},privacy="public")
        print("UPLOAD_CHECKPOINT en",vid,flush=True)
    shorts_upload.wait_processed(api,vid)
    locked.readback(api,vid,"en",MARK,"public")
    print("VERIFIED_PUBLIC en",f"https://www.youtube.com/shorts/{vid}",flush=True)
    if thumb.stat().st_size<2_000_000:
        reply=api.thumbnails().set(videoId=vid,media_body=MediaFileUpload(
            str(thumb),mimetype="image/jpeg")).execute()
        if reply.get("items"):
            print("VERIFIED_THUMBNAIL en",vid,flush=True)


if __name__=="__main__":
    main()
