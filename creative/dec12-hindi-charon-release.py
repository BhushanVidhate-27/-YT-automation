"""Release only the approved, fingerprinted Hindi Charon preview."""
import hashlib, io, json, os, re, subprocess, time
from pathlib import Path
from googleapiclient.http import MediaIoBaseDownload
from drive_handoff import drive_client
import youtube_uploader as uploader

FILE = "14E33xSg4fVjQLyBwARAjI59rTlzLWUh0"
ROOT = "146ONJ6xWbEzryvGzbU-KNR1CeArnhAQw"
SHA = "d683f3c716ea19d91e6c53cc2eb1f184e4f8f3a2e18b3df9cf181aedfd896cd3"
CHANNEL = "UC_zLC-i_Bu5SykpVX8YKyJA"
TITLE = "बर्फ़ के ज़माने में लोग कपड़े कैसे सिलते थे?"
MARK = "YT-AUTO-EPISODE:ice-age-bone-needle-dec12:hi"
SOURCE = "https://humanorigins.si.edu/evidence/behavior/making-clothing/bone-and-ivory-needles"
DESC = ("हड्डी की एक छोटी सुई से पता चलता है कि हिम युग में लोग गर्म, शरीर पर ठीक बैठने वाले कपड़े कैसे सिलते थे। "
        "दृश्य समझाने के लिए बनाए गए चित्र हैं।\n\nस्रोत: " + SOURCE + "\n\n" + MARK + "\n#Shorts")

def get_video():
    drive = drive_client()
    meta = drive.files().get(fileId=FILE, fields="id,name,parents,size,trashed,mimeType,sha256Checksum", supportsAllDrives=True).execute()
    if (meta["id"],meta["name"],meta.get("parents"),meta.get("sha256Checksum"),meta.get("size"),meta.get("mimeType"),meta.get("trashed")) != (
            FILE,"ice-age-bone-needle-hi-reviewed.mp4",[ROOT],SHA,"2515328","video/mp4",False):
        raise RuntimeError("The owner-selected source did not match its expected Drive identity")
    video = Path("ice-age-bone-needle-hi-reviewed.mp4")
    with video.open("wb") as out:
        d = MediaIoBaseDownload(out,drive.files().get_media(fileId=FILE,supportsAllDrives=True))
        done = False
        while not done:
            _,done = d.next_chunk(num_retries=2)
    if video.stat().st_size != 2515328 or hashlib.sha256(video.read_bytes()).hexdigest() != SHA:
        raise RuntimeError("Drive video digest mismatch")
    probe = json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(video)]))
    v = [s for s in probe["streams"] if s["codec_type"] == "video"]
    a = [s for s in probe["streams"] if s["codec_type"] == "audio"]
    seconds = float(probe["format"]["duration"])
    if len(v)!=1 or len(a)!=1 or v[0]["height"]<=v[0]["width"] or not 26.1<=seconds<=26.4:
        raise RuntimeError("Unexpected dimensions, audio or runtime")
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(video),"-f","null","-"],check=True)
    print("HINDI_NEEDLE_SOURCE_VERIFIED", seconds, v[0]["width"], v[0]["height"], flush=True)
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
                if MARK in d or title.casefold().removesuffix(" #shorts").strip()==TITLE.casefold():
                    if sn["channelId"]!=CHANNEL:
                        raise RuntimeError("Unexpected channel for a matching video")
                    found.append(row)
                elif re.search(r"हड्डी की सुई|कपड़े कैसे सिलते|ice age bone needle",title+" "+d,re.I):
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
    if os.environ.get("EXPECTED_CHANNEL_ID") != CHANNEL:
        raise RuntimeError("Hindi account guard failed")
    video = get_video()
    api = uploader.youtube_client()
    rows = api.channels().list(part="id,snippet,contentDetails",mine=True).execute().get("items",[])
    if len(rows)!=1 or rows[0]["id"]!=CHANNEL:
        raise RuntimeError("Wrong Hindi YouTube channel")
    print("HINDI_NEEDLE_ENGLISH_CHANNEL",rows[0]["snippet"]["title"],flush=True)
    row = existing(api,rows[0]["contentDetails"]["relatedPlaylists"]["uploads"])
    if row:
        if row["status"].get("privacyStatus")!="public":
            raise RuntimeError("An existing non-public needle copy needs reconciliation; no duplicate created")
        vid=row["id"]
    else:
        vid=uploader.upload_private(api,video,TITLE,DESC,metadata={"tags":["हिम युग","हड्डी की सुई","प्राचीन इतिहास","archaeology"],"containsSyntheticMedia":True,"defaultLanguage":"hi","defaultAudioLanguage":"hi"},privacy="public")
        print("HINDI_NEEDLE_UPLOAD_CHECKPOINT",vid,flush=True)
    for _ in range(28):
        rows=api.videos().list(part="snippet,status,processingDetails",id=vid).execute().get("items",[])
        if len(rows)==1:
            v=rows[0]; s=v["status"]; p=v.get("processingDetails",{}).get("processingStatus")
            if s.get("uploadStatus") in ("failed","rejected","deleted") or p in ("failed","terminated"):
                raise RuntimeError("YouTube processing failed; do not reupload")
            if s.get("privacyStatus")=="public" and s.get("uploadStatus")=="processed" and v["snippet"]["channelId"]==CHANNEL:
                print("HINDI_NEEDLE_VERIFIED_PUBLIC", "https://www.youtube.com/shorts/"+vid, flush=True)
                return
        time.sleep(10)
    raise RuntimeError("YouTube processing not yet verified; use the checkpoint, do not reupload")

if __name__=="__main__":
    main()
