"""Explicit one-off publishing of the two user-selected November 24 assets.

Never scans or publishes the backlog; no scheduled trigger. Existing private
documentary is promoted in place, never inserted again.
"""
import json
import os
import subprocess
import tempfile
from pathlib import Path

LONG_ID="gha_45387352022_1"
LONG_VIDEO="jQzJzqXWsjI"
SHORT_RUN="45413752939"

def one(items,label):
    if len(items)!=1:raise RuntimeError("Expected exactly one "+label)
    return items[0]

def fetch(service,item,path):
    from drive_handoff import download_media
    download_media(service,item["id"],path)
    if path.stat().st_size!=int(item["size"]):
        raise RuntimeError("Incomplete Drive download")

def media_info(path,short):
    info=json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(path)],timeout=30,text=True))
    video=one([s for s in info["streams"] if s["codec_type"]=="video"],"video stream")
    audio=one([s for s in info["streams"] if s["codec_type"]=="audio"],"audio stream")
    duration=float(info["format"]["duration"])
    if video["codec_name"]!="h264" or audio["codec_name"]!="aac":
        raise RuntimeError("Wrong media encoding")
    if short and (video["height"]<=video["width"] or not 1<=duration<=180):
        raise RuntimeError("Not an eligible portrait Short")
    if not short and (video["width"]<=video["height"] or duration<=60):
        raise RuntimeError("Not a landscape long video")
    subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(path),"-f","null","-"],check=True,timeout=180)
    return duration

def verify_owner(yt,video_id,channel,marker):
    result=one(yt.videos().list(part="snippet,status",id=video_id).execute().get("items",[]),"owned video")
    if result["snippet"]["channelId"]!=channel or marker not in result["snippet"]["description"]:
        raise RuntimeError("Video ownership or production marker mismatch")
    return result

def channel_id(yt):
    row=one(yt.channels().list(part="id",mine=True).execute().get("items",[]),"YouTube channel")
    print("Authenticated YouTube channel:",row["id"],flush=True)
    return row["id"]

def publish_short():
    from drive_handoff import drive_client,list_children,download_json,update_manifest,upload_file
    from youtube_uploader import youtube_client,existing_uploads,upload_private
    from shorts_upload import wait_processed
    service=drive_client()
    root=os.environ["GOOGLE_DRIVE_FOLDER_ID"]
    folder=one(list_children(service,root,"short_preview_"+SHORT_RUN),"short preview folder")["id"]
    files={x["name"]:x for x in list_children(service,folder)}
    report=download_json(service,files["short_report.json"]["id"])
    if report.get("test_only") or report.get("language")!="en":
        raise RuntimeError("Not original narrated preview")
    yt=youtube_client()
    channel=channel_id(yt)
    marker="YT-AUTO-EPISODE:short-preview-"+SHORT_RUN+":en"
    checkpoint=files.get("PUBLIC_TEST_UPLOAD.json")
    known=existing_uploads(yt)
    with tempfile.TemporaryDirectory() as directory:
        path=Path(directory)/"short_en.mp4"
        fetch(service,files[path.name],path)
        seconds=media_info(path,True)
        if abs(seconds-float(report["seconds"]))>.15:raise RuntimeError("Duration mismatch")
        state=download_json(service,checkpoint["id"]) if checkpoint else {}
        if state and state.get("run_id")!=SHORT_RUN:raise RuntimeError("Checkpoint mismatch")
        vid=state.get("id") or known.get(marker)
        if not vid:
            vid=upload_private(yt,path,"Why This Ancient Cup Empties Itself #Shorts",
                "An animated educational illustration of the siphon principle. AI-assisted narration and diagrams.\n\n"+marker,privacy="public")
        state={"run_id":SHORT_RUN,"id":vid,"privacy":"pending"}
        local=Path(directory)/"PUBLIC_TEST_UPLOAD.json"
        if checkpoint:update_manifest(service,checkpoint["id"],state)
        else:
            local.write_text(json.dumps(state))
            checkpoint={"id":upload_file(service,folder,local)["drive_id"]}
        verify_owner(yt,vid,channel,marker)
        wait_processed(yt,vid)
        state["privacy"]="public"
        update_manifest(service,checkpoint["id"],state)
        print("Verified public Short: https://www.youtube.com/shorts/"+vid,flush=True)

def publish_long():
    from drive_handoff import drive_client,list_children,download_json,update_manifest
    from youtube_uploader import youtube_client
    from shorts_upload import wait_processed
    service=drive_client()
    root=os.environ["GOOGLE_DRIVE_FOLDER_ID"]
    folder=one(list_children(service,root,"episode_"+LONG_ID),"long-form folder")["id"]
    item=one(list_children(service,folder,"READY.json"),"long-form manifest")
    manifest=download_json(service,item["id"])
    entry=manifest.get("youtube",{}).get("en",{})
    if manifest.get("production_id")!=LONG_ID or entry.get("id")!=LONG_VIDEO:
        raise RuntimeError("Saved long video checkpoint does not match selected existing upload")
    yt=youtube_client()
    channel=channel_id(yt)
    marker="YT-AUTO-EPISODE:"+LONG_ID+":en"
    result=verify_owner(yt,LONG_VIDEO,channel,marker)
    if result["status"]["privacyStatus"]!="public":
        # Existing OAuth authorization must allow videos.update; never re-upload
        # to bypass insufficient authorization or a private-only API project.
        # Request the existing token's optional force-ssl scope only for this action.
        os.environ["ENABLE_CAPTION_UPLOAD"]="true"
        yt=youtube_client()
        status=result["status"]
        body={"id":LONG_VIDEO,"status":{"privacyStatus":"public","selfDeclaredMadeForKids":status.get("selfDeclaredMadeForKids",False)}}
        if "containsSyntheticMedia" in status:
            body["status"]["containsSyntheticMedia"]=status["containsSyntheticMedia"]
        from google.auth.exceptions import RefreshError
        try:
            yt.videos().update(part="status",body=body).execute()
        except RefreshError as exc:
            if "invalid_scope" in str(exc):
                raise RuntimeError("Existing YouTube refresh token does not authorize youtube.force-ssl; one-time OAuth reauthorization is required to promote this existing video. No duplicate upload attempted.") from None
            raise
    wait_processed(yt,LONG_VIDEO)
    entry["privacy"]="public"
    entry["public_test_verified"]=True
    update_manifest(service,item["id"],manifest)
    print("Verified public long video: https://www.youtube.com/watch?v="+LONG_VIDEO,flush=True)

if __name__=="__main__":
    import sys
    {"short":publish_short,"long":publish_long}[sys.argv[1]]()
