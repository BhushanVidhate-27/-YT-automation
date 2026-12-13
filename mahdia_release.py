import hashlib, json, os, re, subprocess, sys, time
from pathlib import Path
from youtube_uploader import youtube_client, upload_private

SOURCE="https://archeologie.culture.gouv.fr/archeo-sous-marine/en/heavy-gear-and-mahdia-shipwreck"
CONFIG={
    "en": ("UCXYxSiHSNiTv7ARKm3CXHLQ", "A Diver Found Marble Columns at the Bottom of the Sea", "Sponge divers off Tunisia found a shipwreck carrying marble columns, sculptures and furniture. Illustrated reconstruction.", ["Mahdia shipwreck","underwater archaeology","ancient history"]),
    "hi": ("UC_zLC-i_Bu5SykpVX8YKyJA", "समुद्र की तह में संगमरमर के खंभे कैसे पहुँचे?", "ट्यूनीशिया के पास गोताखोरों को एक डूबा जहाज़ मिला। उसमें संगमरमर के खंभे, मूर्तियाँ और सजावटी सामान था। दृश्य चित्रात्मक पुनर्निर्माण हैं।", ["महदिया","प्राचीन इतिहास","समुद्री पुरातत्व"]),
}

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def verify_english():
    src=Path("approved/Mahdia-Diver-Style.mp4")
    r=json.loads(Path("approved/review.json").read_text())
    if r.get("passed") is not True or r.get("published") is not False or r.get("unchanged_audio") is not True or r.get("source_run")!=49062229151 or digest(src)!=r.get("video_sha256"):
        raise RuntimeError("Wrong or unapproved Mahdia source")
    rows=r["scene_checks"]
    if len(rows)!=8 or {x["scene"] for x in rows}!=set(range(1,9)) or not all(x.get(k) is True for x in rows for k in ("style_match","no_ancient_person","prop_and_action_correct","no_text_or_ui")):
        raise RuntimeError("Unapproved visual scene")
    return src,r

def release(lang,video,min_sec,max_sec):
    channel,title,blurb,tags=CONFIG[lang]
    if not video.name.endswith("_"+lang+".mp4") or os.environ.get("EXPECTED_CHANNEL_ID")!=channel:
        raise RuntimeError("Release channel guard failed")
    p=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(video)]))
    v=[x for x in p["streams"] if x["codec_type"]=="video"]
    a=[x for x in p["streams"] if x["codec_type"]=="audio"]
    if len(v)!=1 or len(a)!=1 or (v[0]["width"],v[0]["height"])!=(720,1280) or not min_sec<=float(p["format"]["duration"])<=max_sec:
        raise RuntimeError("Release media has unexpected streams, dimensions or duration")
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(video),"-f","null","-"],check=True)
    api=youtube_client()
    channels=api.channels().list(part="id,snippet,contentDetails",mine=True).execute().get("items",[])
    if len(channels)!=1 or channels[0]["id"]!=channel:
        raise RuntimeError("Authenticated YouTube channel mismatch")
    if lang=="en" and re.sub(r"[^a-z0-9]","",channels[0]["snippet"]["title"].lower())!="casual1x":
        raise RuntimeError("Approved English channel name mismatch")
    marker="YT-AUTO-EPISODE:mahdia-diver-dec13:"+lang
    desc=blurb+"\n\n"+SOURCE+"\n\n"+marker+"\n#Shorts"
    playlist=channels[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    token=None
    found=[]
    for _ in range(10):
        rows=api.playlistItems().list(part="contentDetails",playlistId=playlist,maxResults=50,pageToken=token).execute()
        ids=[x["contentDetails"]["videoId"] for x in rows.get("items",[])]
        if ids:
            for x in api.videos().list(part="snippet,status",id=",".join(ids)).execute().get("items",[]):
                s=x["snippet"]
                d=s.get("description","")
                if marker in d:
                    if s["channelId"]!=channel or s["title"]!=title or x["status"].get("privacyStatus")!="public":
                        raise RuntimeError("Existing checkpoint requires reconciliation; no duplicate uploaded")
                    found.append(x["id"])
                elif re.search(r"\bmahdia\b|marble columns.{0,45}(?:shipwreck|sea)|महदिया|माहदिया|समुद्र की तह में संगमरमर",s["title"]+" "+d,re.I):
                    raise RuntimeError("Similar unmarked Mahdia upload, reconcile before posting")
        token=rows.get("nextPageToken")
        if not token:
            break
    else:
        raise RuntimeError("Channel inventory incomplete")
    if len(found)>1:
        raise RuntimeError("Multiple release markers; no further upload")
    vid=found[0] if found else upload_private(api,video,title,desc,metadata={"tags":tags,"containsSyntheticMedia":True},privacy="public")
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}",vid):
        raise RuntimeError("YouTube returned an invalid receipt")
    print("MAHDIA_UPLOAD_CHECKPOINT",lang,vid,flush=True)
    for _ in range(24):
        results=api.videos().list(part="snippet,status,processingDetails",id=vid).execute().get("items",[])
        if len(results)==1:
            r=results[0]; status=r["status"]
            if status.get("uploadStatus") in ("failed","rejected","deleted"):
                raise RuntimeError("YouTube rejected video; do not reupload")
            if r["snippet"]["channelId"]==channel and marker in r["snippet"].get("description","") and status.get("privacyStatus")=="public" and status.get("uploadStatus")=="processed":
                link="https://www.youtube.com/shorts/"+vid
                print("MAHDIA_VERIFIED_PUBLIC",lang,link,flush=True)
                Path("release-"+lang+".json").write_text(json.dumps({"language":lang,"public":True,"url":link,"channel_id":channel,"source_sha256":digest(video)}))
                return
        time.sleep(8)
    raise RuntimeError("Upload accepted but processing not verified; check receipt before another action")

if __name__=="__main__":
    import shutil
    src,r=verify_english()
    video=Path("mahdia_en.mp4")
    shutil.copyfile(src,video)
    release("en",video,32.20,32.46)
