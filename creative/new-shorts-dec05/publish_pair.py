from datetime import datetime, timezone
import base64, hashlib, json, os, sys, time
from googleapiclient.http import MediaFileUpload
from googleapiclient.errors import HttpError
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from youtube_uploader import youtube_client,existing_uploads,upload_private

release=json.loads(Path("ops/publish-new-shorts-dec05.json").read_text())
assert release["approved"] in {"verified-cuts-and-narration","owner-approved-entertainment-previews"}
assert datetime.now(timezone.utc).date().isoformat()=="2026-12-05"
briefs={"en":"roman-road-mile-marker","hi":"harappan-stone-weights"}
videos=release["videos"]
assert videos and set(videos)<=set(briefs)
target={}
covers={}
for lang,digest in release.get("covers",{}).items():
    assert lang in videos
    path=Path(__file__).parent/f"new-thumb-{lang}.jpg.b64"
    jpeg=base64.b64decode(path.read_text().strip(),validate=True)
    assert 5000<len(jpeg)<2_000_000 and hashlib.sha256(jpeg).hexdigest()==digest
    out=Path(f"release-thumb-{lang}.jpg")
    out.write_bytes(jpeg)
    covers[lang]=(out,digest)
for lang,digest in videos.items():
    b=json.loads((Path(__file__).parent/f"{lang}.json").read_text())
    m=Path(f"reviewed-{lang}")/"new-short-output"/f"{briefs[lang]}-{lang}.mp4"
    report=json.loads((m.parent/"report.json").read_text())
    assert b["id"]==briefs[lang] and report["id"]==b["id"] and report["visual_shots"]==8
    assert report["voice_report"]["provider"]=="Google Gemini TTS" and 12<=report["duration"]<61
    assert hashlib.sha256(m.read_bytes()).hexdigest()==digest
    for key in ("duration","sources","beats"): assert report[key]
    suffix={"en":"ENGLISH","hi":"HINDI"}[lang]
    for var in ("CLIENT_ID","CLIENT_SECRET","REFRESH_TOKEN"):
        os.environ["YOUTUBE_"+var]=os.environ[var+"_"+suffix]
    yt=youtube_client()
    matches=yt.channels().list(part="id",mine=True).execute()["items"]
    channel=os.environ["CHANNEL_"+suffix]
    assert len(matches)==1 and matches[0]["id"]==channel
    code=f"YT-AUTO-EPISODE:{b['id']}-20261205:{lang}"
    existing=existing_uploads(yt).get(code)
    target[lang]=(b,m,yt,channel,code,existing)
assert len({x[3] for x in target.values()})==len(target)

def observe(yt,vid,channel,code):
    items=yt.videos().list(id=vid,part="snippet,status,processingDetails").execute()["items"]
    if len(items)!=1:raise RuntimeError("Uploaded video missing from inventory")
    item=items[0]
    if item["snippet"]["channelId"]!=channel or code not in item["snippet"]["description"].splitlines() or item["status"]["privacyStatus"]!="public":
        raise RuntimeError("Channel, episode ID or requested visibility did not reconcile; do not reinsert")
    return item

receipt={}
path=Path("shorts-receipts.json")
for lang,(b,m,yt,channel,code,existing) in target.items():
    if existing:
        observe(yt,existing,channel,code)
        vid=existing
    else:
        desc="Illustrated ancient history.\n\nSources:\n"+"\n".join(s["url"] for s in b["sources"])+"\n\n#Shorts\n\n"+code
        if release["approved"]=="owner-approved-entertainment-previews":
            note={
                "en":"Stylized historical animation for entertainment. The actual Camin milestone is inscribed III; the artwork is not a facsimile.",
                "hi":"मनोरंजन के लिए बनाई गई ऐतिहासिक ऐनिमेशन। तराज़ू का दृश्य एक कलात्मक चित्रण है; हड़प्पा में पत्थर के बाट इस्तेमाल होते थे।",
            }
            desc=note[lang]+"\n\n"+desc
        vid=upload_private(yt,m,b["title"],desc,{"containsSyntheticMedia":True,"tags":["shorts","ancient history","stickman"]},privacy="public")
    receipt[lang]={"video":vid,"visibility":"unverified"}
    path.write_text(json.dumps(receipt))
    print(f"CANONICAL_SHORT_RECEIPT {lang} {vid}",flush=True)
for lang,(_,_,yt,channel,code,_) in target.items():
    vid=receipt[lang]["video"]
    for _ in range(45):
        current=observe(yt,vid,channel,code)
        proc=current.get("processingDetails",{}).get("processingStatus")
        if proc=="succeeded":
            receipt[lang].update(visibility="public",url="https://www.youtube.com/shorts/"+vid)
            path.write_text(json.dumps(receipt))
            print(f"VERIFIED_PUBLIC_SHORT {lang} {receipt[lang]['url']}",flush=True)
            if lang in covers:
                file,digest=covers[lang]
                try:
                    result=yt.thumbnails().set(videoId=vid,media_body=MediaFileUpload(str(file),mimetype="image/jpeg")).execute()
                except HttpError as exc:
                    print(f"SHORT_COVER_NOT_APPLIED {lang} HTTP {exc.resp.status}",flush=True)
                else:
                    if result.get("items"):
                        receipt[lang]["cover_accepted"]=digest
                        path.write_text(json.dumps(receipt))
                        print(f"SHORT_COVER_ACCEPTED {lang} {digest}",flush=True)
                    else: print(f"SHORT_COVER_NOT_APPLIED {lang} no_receipt",flush=True)
            break
        if proc in ("failed","terminated") or current["status"].get("uploadStatus") in ("failed","rejected","deleted"):
            raise RuntimeError(f"{lang} processing failed; do not reinsert")
        time.sleep(4)
    else:
        raise RuntimeError(f"{lang} processing pending; verify known receipt")
