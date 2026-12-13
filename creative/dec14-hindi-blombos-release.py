"""Release exactly one verified Hindi Blombos Short; never generate media here."""
import hashlib, json, os, re, subprocess, time
from pathlib import Path
from googleapiclient.http import MediaIoBaseDownload
from drive_handoff import drive_client, list_children, upload_file
import youtube_uploader as uploader

FILE = "1Jum0gMJPquU7cqPLrzwx92zh1jGSqCTg"
ROOT = "1IU0PK2cdIWmDT8BrJSw7midvssXCGy78"
SHA = "dd26a613d819e52ff5e7acb6774b6b4c220288e6409f3602da315796f39bed32"
CHANNEL = "UC_zLC-i_Bu5SykpVX8YKyJA"
TITLE = "ब्लोम्बोस गुफा के प्राचीन शंख मोती #Shorts"
MARK = "YT-AUTO-EPISODE:manual-hs-48892378071:hi"
SOURCE = "https://pubmed.ncbi.nlm.nih.gov/15656934/"
PARENT = "112Wz_j4iaps2ElVgoIvb479vAeVmMMjk"
DRAFTS = "1aPrZOSIdOnkGFZTrkPLwZQIVp9ihAwET"
REVIEW = "1b1cBIQS53DfAGINUhLF-6OrMs0UyLqt_"
REVIEW_SHA = "8655d25c6c2a49db9d469b5fbde2eaf4ef346ff9cfd6cb79d131b2f391986f7d"
RECEIPT = "1UOzGjgo7-Hce_d-VUb7sg_RaFT1rF8C1"
RECEIPT_SHA = "16869146b466e72af11b9109de6d5522e6d3b7a436c2b970018282f128663997"
INTENT = "dec14-blombos-hindi-upload-intent.json"
DESC = ("दक्षिण अफ्रीका की ब्लोम्बोस गुफा में मिले छेद वाले छोटे शंखों पर घिसाव के निशान हैं। "
        "इनसे सुराग मिलता है कि करीब 75,000 साल पहले लोग शंखों को पिरोते थे। "
        "चित्र ऐतिहासिक पुनर्निर्माण हैं।\n\nस्रोत: " + SOURCE + "\n\n" + MARK + "\n#Shorts")

def checked_report(drive, identifier, expected_hash):
    meta = drive.files().get(fileId=identifier, fields="parents,trashed,sha256Checksum", supportsAllDrives=True).execute()
    if meta.get("parents") != [PARENT] or meta.get("trashed") is not False or meta.get("sha256Checksum") != expected_hash:
        raise RuntimeError("Review provenance mismatch")
    data = drive.files().get_media(fileId=identifier,supportsAllDrives=True).execute()
    if hashlib.sha256(data).hexdigest() != expected_hash:
        raise RuntimeError("Review bytes mismatch")
    return json.loads(data)

def get_video(drive):
    for folder, expected_parent in ((PARENT,DRAFTS),(DRAFTS,ROOT)):
        meta = drive.files().get(fileId=folder, fields="parents,trashed", supportsAllDrives=True).execute()
        if meta.get("parents") != [expected_parent] or meta.get("trashed") is not False:
            raise RuntimeError("Hindi Drive folder ancestry mismatch")
    report = checked_report(drive, REVIEW, REVIEW_SHA)
    receipt = checked_report(drive, RECEIPT, RECEIPT_SHA)
    if report.get("passed") is not True or report.get("video_sha256") != SHA or receipt.get("draft_only") is not True or receipt.get("title") != TITLE:
        raise RuntimeError("Original editor/review gates did not match")

    meta = drive.files().get(fileId=FILE, fields="id,name,parents,size,trashed,mimeType,sha256Checksum", supportsAllDrives=True).execute()
    if (meta["id"],meta["name"],meta.get("parents"),meta.get("sha256Checksum"),meta.get("size"),meta.get("mimeType"),meta.get("trashed")) != (
            FILE,"short_hi.mp4",[PARENT],SHA,"4184290","video/mp4",False):
        raise RuntimeError("The owner-selected source did not match its expected Drive identity")
    video = Path("short_hi.mp4")
    with video.open("wb") as out:
        d = MediaIoBaseDownload(out,drive.files().get_media(fileId=FILE,supportsAllDrives=True))
        done = False
        while not done:
            _,done = d.next_chunk(num_retries=2)
    if video.stat().st_size != 4184290 or hashlib.sha256(video.read_bytes()).hexdigest() != SHA:
        raise RuntimeError("Drive video digest mismatch")
    probe = json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(video)]))
    v = [s for s in probe["streams"] if s["codec_type"] == "video"]
    a = [s for s in probe["streams"] if s["codec_type"] == "audio"]
    seconds = float(probe["format"]["duration"])
    if len(v)!=1 or len(a)!=1 or v[0]["height"]<=v[0]["width"] or not 46.1<=seconds<=46.5:
        raise RuntimeError("Unexpected dimensions, audio or runtime")
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(video),"-f","null","-"],check=True)
    print("HINDI_BLOMBOS_SOURCE_VERIFIED", seconds, v[0]["width"], v[0]["height"], flush=True)
    return video

def existing(api,playlist):
    found = []
    token = None
    for _ in range(10):
        page = api.playlistItems().list(part="contentDetails",playlistId=playlist,maxResults=50,pageToken=token).execute()
        ids = [o["contentDetails"]["videoId"] for o in page.get("items",[])]
        if ids:
            rows = api.videos().list(part="snippet,status",id=",".join(ids)).execute().get("items",[])
            for row in rows:
                sn = row["snippet"]
                title = sn["title"]
                d = sn.get("description","")
                if MARK in d or title.casefold().removesuffix(" #shorts").strip()==TITLE.casefold().removesuffix(" #shorts").strip():
                    if sn["channelId"]!=CHANNEL:
                        raise RuntimeError("Unexpected channel for a matching video")
                    found.append(row)
                elif re.search(r"ब्लोम्बोस|ब्लॉम्बोस|blombos",title+" "+d,re.I):
                    raise RuntimeError("Unmarked similar needle video detected; no duplicate created")
        token=page.get("nextPageToken")
        if not token:
            break
    else:
        raise RuntimeError("Could not finish channel inventory before authorizing upload")
    if len(found)>1:
        raise RuntimeError("Multiple matching uploads; no duplicate created")
    return found[0] if found else None

def main():
    if os.environ.get("EXPECTED_CHANNEL_ID") != CHANNEL or os.environ.get("GOOGLE_DRIVE_FOLDER_ID") != ROOT:
        raise RuntimeError("Hindi account guard failed")
    drive = drive_client()
    video = get_video(drive)
    api = uploader.youtube_client()
    rows = api.channels().list(part="id,snippet,contentDetails",mine=True).execute().get("items",[])
    if len(rows)!=1 or rows[0]["id"]!=CHANNEL:
        raise RuntimeError("Wrong Hindi YouTube channel")
    print("HINDI_BLOMBOS_CHANNEL",rows[0]["snippet"]["title"],flush=True)
    row = existing(api,rows[0]["contentDetails"]["relatedPlaylists"]["uploads"])
    if row:
        if row["status"].get("privacyStatus")!="public":
            raise RuntimeError("An existing non-public Blombos copy needs reconciliation; no duplicate created")
        vid=row["id"]
    else:
        # Persist intent before any upload to prevent duplicate retries.
        if list_children(drive,PARENT,INTENT):
            raise RuntimeError("Prior upload intent exists without a canonical receipt; check Studio")
        intent = Path(INTENT)
        intent.write_text(json.dumps({"marker":MARK,"sha256":SHA,"channel":CHANNEL}))
        upload_file(drive,PARENT,intent)
        vid=uploader.upload_private(api,video,TITLE,DESC,metadata={"tags":["ब्लोम्बोस गुफा","शंख मोती","प्राचीन इतिहास","archaeology"],"containsSyntheticMedia":True,"defaultLanguage":"hi","defaultAudioLanguage":"hi"},privacy="public")
        print("HINDI_BLOMBOS_UPLOAD_CHECKPOINT",vid,flush=True)
    for _ in range(28):
        rows=api.videos().list(part="snippet,status,processingDetails",id=vid).execute().get("items",[])
        if len(rows)==1:
            v=rows[0]; s=v["status"]; p=v.get("processingDetails",{}).get("processingStatus")
            if s.get("uploadStatus") in ("failed","rejected","deleted") or p in ("failed","terminated"):
                raise RuntimeError("YouTube processing failed; do not reupload")
            if s.get("privacyStatus")=="public" and s.get("uploadStatus")=="processed" and v["snippet"]["channelId"]==CHANNEL:
                print("HINDI_BLOMBOS_VERIFIED_PUBLIC", "https://www.youtube.com/shorts/"+vid, flush=True)
                return
        time.sleep(10)
    raise RuntimeError("YouTube processing not yet verified; use the checkpoint, do not reupload")

if __name__=="__main__":
    main()
