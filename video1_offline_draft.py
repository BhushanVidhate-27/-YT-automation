"""One-time Video 1 offline draft. No image, speech or LLM API calls."""
import hashlib, json, os, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw
import episode_checkpoint as cp
import captioning
from documentary_enhancements import media_duration
from production_standards import validate_source_image

ROOT=Path("output")
WORK=ROOT/"scenes"
DRAFT=ROOT/"video1-draft"
VIDEO=DRAFT/"documentary_hi.mp4"
CAP=DRAFT/"captions_hi.srt"
REPORT=DRAFT/"draft-report.json"
def guard():
    if not (os.getenv("VIDEO1_OFFLINE_DRAFT")=="true" and os.getenv("RESUME_RUN_ID")=="46165198531"
            and os.getenv("MANUAL_PRIVATE_TEST")=="true" and os.getenv("MANUAL_PUBLIC_RELEASE")=="false"):
        raise RuntimeError("Only original private Video 1 draft is permitted")
    DRAFT.mkdir(parents=True,exist_ok=True)

def run(*args):
    subprocess.run(list(args),check=True)
def read(path):
    return json.loads(path.read_text(encoding="utf-8"))
def render():
    guard()
    cp.start()
    scenes=read(ROOT/"hindi_scenes.json")
    plan=read(ROOT/"visual_plan.json")
    if not isinstance(scenes,list) or len(scenes)!=101 or len(plan)!=len(scenes):
        raise RuntimeError("Expected original 101-scene checkpoint")
    audit=read(ROOT/"manual_image_review.json")
    blocked=read(ROOT/"blocked_image_prompts.json") if (ROOT/"blocked_image_prompts.json").exists() else {}
    lengths=[];clips=[];placeholders=[]
    for i,text in enumerate(scenes):
        source=WORK/("audio_hi_%03d.mp3"%i)
        if not source.is_file() or source.stat().st_size<1000:
            raise RuntimeError("Saved narration missing: "+str(i))
        padded=DRAFT/("audio_%03d.wav"%i)
        run("ffmpeg","-v","error","-y","-i",str(source),"-af","apad=pad_dur=0.30","-ar","24000","-ac","1",str(padded))
        length=media_duration(padded)
        lengths.append(length)
        image=WORK/("image_%03d.jpg"%i)
        row=audit.get(str(i),{})
        approved=(str(i) not in blocked and row.get("passed") is True and image.is_file()
                  and row.get("sha256")==cp.sha(image))
        if approved:
            try:validate_source_image(image)
            except (ValueError,OSError,RuntimeError):approved=False
        if not approved:
            placeholders.append(i)
            image=DRAFT/("placeholder_%03d.jpg"%i)
            im=Image.new("RGB",(1280,720),"#19242e")
            draw=ImageDraw.Draw(im)
            draw.text((50,50),"VIDEO 1 - PRIVATE DRAFT",fill="white")
            draw.text((50,90),f"Illustration pending - scene {i+1}",fill="white")
            im.save(image,quality=90)
        clip=DRAFT/("clip_%03d.mp4"%i)
        run("ffmpeg","-v","error","-y","-loop","1","-framerate","24","-i",str(image),"-i",str(padded),
            "-vf","scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=0x19242e,setsar=1,format=yuv420p",
            "-c:v","libx264","-preset","ultrafast","-crf","20","-threads","2","-c:a","aac","-b:a","128k","-ar","48000","-ac","2","-t",str(length),str(clip))
        clips.append(clip)
        print("Offline scene",i+1,"/101", "placeholder" if not approved else "saved approved image",flush=True)
    playlist=DRAFT/"concat.txt"
    playlist.write_text("".join("file '"+p.name+"'\n" for p in clips),encoding="utf-8")
    run("ffmpeg","-v","error","-y","-f","concat","-safe","0","-i",str(playlist),"-c","copy","-movflags","+faststart",str(VIDEO))
    captioning.save_srt(scenes,lengths,CAP)
    run("ffmpeg","-v","error","-xerror","-i",str(VIDEO),"-f","null","-")
    duration=media_duration(VIDEO)
    if VIDEO.stat().st_size<50000 or abs(duration-sum(lengths))>8:
        raise RuntimeError("Draft duration or file size invalid")
    report={"episode":"46165198531","status":"PRIVATE_UNREVIEWED_DRAFT","scenes":len(scenes),"placeholders":placeholders,"duration_seconds":duration,"sha256":cp.sha(VIDEO),"generation_api_calls":0}
    REPORT.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print("OFFLINE MP4 READY",VIDEO,duration,"seconds",len(placeholders),"placeholders",flush=True)

def deliver():
    guard()
    report=read(REPORT)
    if report["sha256"]!=cp.sha(VIDEO):raise RuntimeError("Draft changed")
    from drive_handoff import drive_client,create_folder,upload_file,list_children,download_json
    service=drive_client()
    folder=create_folder(service,os.environ["GOOGLE_DRIVE_FOLDER_ID"],"video1-46165198531-private-draft")
    print("DRAFT_DRIVE_FOLDER=https://drive.google.com/drive/folders/"+folder,flush=True)
    saved=upload_file(service,folder,VIDEO)
    print("DRAFT_MP4=https://drive.google.com/file/d/"+saved["drive_id"]+"/view",flush=True)
    for p in (CAP,REPORT):upload_file(service,folder,p)
    from youtube_uploader import youtube_client,existing_uploads,upload_private
    yt=youtube_client()
    channels=yt.channels().list(part="id",mine=True).execute().get("items",[])
    if [x["id"] for x in channels]!=[os.environ["EXPECTED_YOUTUBE_CHANNEL_ID"]]:raise RuntimeError("Channel mismatch")
    marker="YT-AUTO-EPISODE:manual-hl-46165198531:hi"
    video_id=existing_uploads(yt).get(marker)
    if not video_id:
        intent=DRAFT/"upload-intent.json"
        if list_children(service,folder,intent.name):raise RuntimeError("Prior upload intent; reconcile before retrying")
        intent.write_text(json.dumps({"marker":marker,"sha256":report["sha256"]}),encoding="utf-8")
        upload_file(service,folder,intent)
        topic=str(read(ROOT/"discovery.json").get("research",{}).get("topic","Hindi historical documentary"))
        title=("Video 1 | "+topic+" | Private draft")[:100]
        video_id=upload_private(yt,VIDEO,title,"Private offline draft; illustration review pending.\n"+marker,metadata={"containsSyntheticMedia":True,"tags":[]},privacy="private")
    print("DRAFT_YOUTUBE=https://www.youtube.com/watch?v="+video_id,flush=True)
    items=yt.videos().list(part="snippet,status",id=video_id).execute().get("items",[])
    if len(items)!=1 or items[0]["snippet"]["channelId"]!=os.environ["EXPECTED_YOUTUBE_CHANNEL_ID"] or items[0]["status"]["privacyStatus"]!="private":raise RuntimeError("Upload verification failed")
    print("PRIVATE_UPLOAD_VERIFIED",video_id,items[0]["status"].get("uploadStatus"),flush=True)

if __name__=="__main__":
    {"render":render,"deliver":deliver}[sys.argv[1]]()
