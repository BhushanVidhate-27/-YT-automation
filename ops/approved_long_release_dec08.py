import hashlib, json, os, subprocess, sys, time
from pathlib import Path
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from PIL import Image
from drive_handoff import drive_client, download_media

EDITION = json.loads("{\"en\":{\"title\":\"What Did Ancient People Do for Fun After Dark?\",\"summary\":\"Before electric lights, what did people do when the sun went down? Around the fire and by the light of oil lamps, stories and games offered plenty to do. This animated explainer looks at what the evidence actually tells us, from firelight conversations to the Royal Game of Ur.\",\"label\":\"Sources\",\"credit\":\"AI-assisted historical illustrations and narration.\",\"tags\":\"#AncientHistory #HistoryExplained #AncientGames\",\"sources\":[\"https://pmc.ncbi.nlm.nih.gov/articles/PMC4191796/\",\"https://www.metmuseum.org/art/collection/search/241632\",\"https://www.britishmuseum.org/collection/object/W_1928-1009-378\",\"https://www.metmuseum.org/art/collection/search/548355\"],\"media\":[\"1S2zoBe2lOdTVJH7J6qscfuNz2RnxDdk1\",\"dc9532f266de4c30f9a7b45da357a4973491c2fe2bd3d7d7fa3f937065a04e44\"],\"cover\":[\"1M7Fz5u4V1QuZ4fT6_5dLO8x12lEGx7tz\",\"b54c54c28cdb3d3837174ab1098c75b0cb1fbc6415c6727798b013718f94d455\"],\"duration\":198.207683},\"hi\":{\"title\":\"नल से पहले इंसान पीने का पानी कहाँ से लाते थे?\",\"summary\":\"न नल, न फ़िल्टर। फिर लोग पीने का पानी कहाँ से लाते थे? झरनों, पुराने कुओं और शुतुरमुर्ग के अंडों के खोल से बनी बोतलों की कहानी। और एक ज़रूरी सवाल: क्या साफ़ दिखने वाला पानी सच में पीने लायक होता है?\",\"label\":\"स्रोत\",\"credit\":\"एआई की मदद से बनाए गए चित्र और वॉइसओवर।\",\"tags\":\"#प्राचीनइतिहास #HindiExplainer #AncientHistory\",\"sources\":[\"https://doi.org/10.1177/095968369300300309\",\"https://pubmed.ncbi.nlm.nih.gov/20194764/\",\"https://www.cdc.gov/water-emergency/about/\"],\"media\":[\"1MNa1ClO18N0iXZqNGKVkevgaosrVLaJc\",\"322f3c1a804069b6110d76a0c4b5da47277c50dec79712ab18726a745c05685b\"],\"cover\":[\"1s3mMZgVxCGSgKYp2w4LUfWIY7t-bFguh\",\"162cacfd7ab37fa0e51930fa7c6dbd75fdd8aee6088cb7323c3a4d12256d63dd\"],\"duration\":303.666016}}")
lang = sys.argv[1]
edition = EDITION[lang]
marker = f"YT-AUTO-EPISODE:approved-long-dec08:{lang}"
target = os.environ["EXPECTED_YOUTUBE_CHANNEL_ID"]
if not target:
    raise RuntimeError("Expected channel secret is missing")
credentials = Credentials(None, refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
    token_uri="https://oauth2.googleapis.com/token", client_id=os.environ["YOUTUBE_CLIENT_ID"],
    client_secret=os.environ["YOUTUBE_CLIENT_SECRET"])
credentials.refresh(Request())
yt = build("youtube", "v3", credentials=credentials, cache_discovery=False)
channels = yt.channels().list(part="contentDetails", mine=True).execute(num_retries=2)["items"]
if len(channels) != 1 or channels[0]["id"] != target:
    raise RuntimeError("Expected YouTube channel mismatch")
playlist = channels[0]["contentDetails"]["relatedPlaylists"]["uploads"]
ids, page = [], None
while True:
    r = yt.playlistItems().list(part="contentDetails", playlistId=playlist, maxResults=50,
                                pageToken=page).execute(num_retries=2)
    ids.extend(x["contentDetails"]["videoId"] for x in r["items"])
    page = r.get("nextPageToken")
    if not page:
        break
known = []
for offset in range(0, len(ids), 50):
    for video in yt.videos().list(part="snippet,status",id=",".join(ids[offset:offset+50])).execute(num_retries=2)["items"]:
        if marker in video["snippet"]["description"]:
            known.append(video)
        elif video["snippet"]["title"].strip() == edition["title"]:
            raise RuntimeError("A matching title already exists; stop rather than duplicate it")
if len(known)>1:
    raise RuntimeError("Duplicate episode marker, refusing to post")
def get_video(video_id):
    rows = yt.videos().list(part="snippet,status", id=video_id).execute(num_retries=2)["items"]
    if len(rows)!=1 or rows[0]["snippet"]["channelId"]!=target or marker not in rows[0]["snippet"]["description"]:
        raise RuntimeError("Video does not match the selected channel and episode")
    return rows[0]
def receipt(video_id, video):
    status = video["status"]
    if status["privacyStatus"]!="public" or status["uploadStatus"]!="processed":
        raise RuntimeError("YouTube did not confirm a processed, public video")
    url="https://www.youtube.com/watch?v="+video_id
    print(f"Verified public long {lang}: {url}",flush=True)
    with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as f:
        f.write(f"Verified public long video ({lang}): {url}\n")
if known and known[0]["status"]["privacyStatus"] == "public":
    receipt(known[0]["id"], get_video(known[0]["id"]))
    sys.exit(0)
drive = drive_client()
mp4 = Path(f"approved_{lang}.mp4")
jpg = Path(f"approved_{lang}.jpg")
def verified_download(key, dest):
    drive_id, expected_hash = edition[key]
    download_media(drive,drive_id,dest)
    with dest.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=expected_hash:
            raise RuntimeError(f"Approved {key} SHA-256 mismatch")
verified_download("cover", jpg)
with Image.open(jpg) as i:
    assert i.format=="JPEG" and i.width/i.height == 16/9 and jpg.stat().st_size < 2_000_000
    i.verify()
if known:
    vid = known[0]["id"]
else:
    verified_download("media", mp4)
    probe = json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(mp4)],text=True))
    assert len(probe["streams"]) == 2
    visual,audio = probe["streams"]
    assert (visual["codec_name"],visual["width"],visual["height"],audio["codec_name"]) == ("h264",1920,1080,"aac")
    assert abs(float(probe["format"]["duration"])-edition["duration"])<0.1
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(mp4),"-f","null","-"], check=True, timeout=180)
    desc = "\n\n".join([edition["summary"],edition["label"]+":\n"+"\n".join(edition["sources"]),edition["credit"],edition["tags"],marker])
    body = {"snippet":{"title":edition["title"],"description":desc,"categoryId":"27",
        "defaultLanguage":lang,"defaultAudioLanguage":lang},
        "status":{"privacyStatus":"private","selfDeclaredMadeForKids":False,"containsSyntheticMedia":True}}
    req = yt.videos().insert(part="snippet,status",body=body,
        media_body=MediaFileUpload(str(mp4),mimetype="video/mp4",chunksize=8*1024*1024,resumable=True),
        notifySubscribers=False)
    result = None
    while result is None:
        _,result = req.next_chunk(num_retries=3)
    vid = result["id"]
    print(f"Private upload checkpoint {lang}: {vid}",flush=True)
    with open(os.environ["GITHUB_STEP_SUMMARY"],"a") as f:
        f.write(f"Private upload checkpoint ({lang}): {vid}\n")
video = get_video(vid)
yt.thumbnails().set(videoId=vid,media_body=MediaFileUpload(str(jpg),mimetype="image/jpeg")).execute(num_retries=2)
print("Single approved thumbnail accepted; no experiment created",flush=True)
for attempt in range(32):
    video = get_video(vid)
    upload = video["status"]["uploadStatus"]
    if upload == "processed": break
    if upload in {"failed","rejected","deleted"}: raise RuntimeError(f"YouTube processing {upload}")
    time.sleep(15)
else:
    raise RuntimeError("Upload processing is still pending")
status = video["status"]
assert status["privacyStatus"] == "private"
patch = {"privacyStatus":"public","selfDeclaredMadeForKids":False,"containsSyntheticMedia":True}
yt.videos().update(part="status",body={"id":vid,"status":patch}).execute(num_retries=2)
receipt(vid,get_video(vid))
