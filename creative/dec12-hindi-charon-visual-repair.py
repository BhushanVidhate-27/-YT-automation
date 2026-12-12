"""Repair only five failed artifact-detail shots in the private Hindi preview."""
import base64, hashlib, json, os, shlex, subprocess, sys
from pathlib import Path
from PIL import ImageOps
sys.path.insert(0,str(Path("creative/new-shorts-dec05").resolve()))
import ancient_image_short as a
from drive_handoff import drive_client, create_folder, list_children, upload_file, download_media

SOURCE="1Xr47DE0I47t6S49Xve5_ZVCbVZSwIv_U"
SHA="63519d2de5a26472d27651e892597a5e307fa4ee38d79c0eb1f0bf17fd9a05fd"
DIRECTIONS={
0:"Two tiny sewing needles on the same black slate tabletop side by side, both the same scale; one thin dark steel needle with a tiny eye and one thin polished ivory-brown bone needle. Each is a long narrow pointed cylinder, not a sword, tile, spear, or blade. No person or floating object.",
1:"Extreme documentary macro of the blunt end of a single thin tan bone sewing needle laid flat on blue-black textured slate. One clearly drilled tiny circular eye in the needle. Only the end of this thin needle is in focus, background falls to blue darkness. No person or other objects.",
3:"Three actual tiny slender archaeological sewing needles laid FLAT on a museum slate tray, each a few centimeters long: dark brown aged bone, straight narrow shaft, sharp pointed end, tiny drilled eye close to the blunt end. Not tools standing up, no human, no labels, no text.",
5:"Macro reconstruction of a very thin tan bone sewing needle and one dark brown thread passing through its tiny drilled eye, over a folded strip of real grain leather. The needle is separate and visibly pointed, aligned above the edge of the hide. No human figure, no face, no hands, no torches. The sewing needle and thread are the sole subject.",
9:"Tactile museum macro photo style: one slim prehistoric bone sewing needle partly worn at the point lies flat on dark slate. Tiny drilled eye at blunt end, pointed tip at other end, old ivory and brown weathered grain. Natural low sidelight, no person, no text or other objects."
}
def run(*args):
    subprocess.run(args,check=True)
def main():
    if os.environ["ANCIENT_IMAGE_FREE_CONFIRMED"]!="true":raise ValueError("Free-only guard required")
    inp=Path("hi-charon-in")
    old=list(inp.rglob("ice-age-bone-needle-hi.mp4"))
    rep=list(inp.rglob("report.json"))
    subs=list(inp.rglob("captions.srt"))
    if len(old)!=1 or len(rep)!=1 or len(subs)!=1 or hashlib.sha256(old[0].read_bytes()).hexdigest()!=SHA:
        raise RuntimeError("Wrong original generated preview")
    audit=json.loads(rep[0].read_text())
    if audit["visual_shots"]!=10 or audit["publish_allowed"] or audit.get("voice_report",{}).get("voice")!="Charon":
        raise RuntimeError("Wrong reviewed pipeline")
    captions=[b.splitlines()[2:] for b in subs[0].read_text().strip().split("\n\n")]
    beats=audit["beats"]
    parts=[]
    for i,beat in enumerate(beats):
        points=[round(beat[k]*24/1000) for k in ("start_ms","cutaway_start_ms","end_ms")]
        parts += [(points[x],points[x+1],i) for x in range(2)]
    if len(captions)!=5 or any(end<=start for start,end,_ in parts):
        raise RuntimeError("Unexpected subtitle or frame grid")
    out=Path("hi-charon-repaired")
    out.mkdir()
    records=[]
    for i,(start,end,beat) in enumerate(parts):
        clip=out/f"shot-{i}.mp4"
        cmd=["ffmpeg","-nostdin","-v","error","-threads","2","-filter_threads","1","-y"]
        n=end-start
        if i in DIRECTIONS:
            raw=a.model_image("Vertical nine by sixteen artifact photo, A high-detail cinematic archaeology documentary macro. Natural blue-black shadows and warm amber specular light, understated, realistic, no characters, no letters. "+DIRECTIONS[i],
                os.environ["CLOUDFLARE_ACCOUNT_ID"],os.environ["CLOUDFLARE_API_TOKEN"])
            art=out/f"replacement-{i}.jpg"
            ImageOps.fit(a.graphic(raw),(720,1280)).save(art,quality=94)
            cap=out/f"replacement-{i}.srt"
            cap.write_text("1\n00:00:00,000 --> "+a.subs(round(n/24*1000))+"\n"+"\n".join(captions[beat])+"\n",encoding="utf-8")
            z=f"1.01+0.08*on/{n}" if i%2==0 else f"1.09-0.08*on/{n}"
            filters=(f"scale=1440:2560,zoompan=z='{z}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d=1:"
                f"s=720x1280:fps=24,setsar=1,subtitles={cap}:force_style='FontName=Noto Sans Devanagari,FontSize=12,MarginV=23,Outline=2,Alignment=2'")
            cmd+=["-loop","1","-framerate","24","-i",str(art),"-vf",filters]
        else:
            cmd+=["-i",str(old[0]),"-vf",f"trim=start_frame={start}:end_frame={end},setpts=PTS-STARTPTS,setsar=1"]
        cmd+=["-frames:v",str(n),"-an","-c:v","libx264","-preset","fast","-pix_fmt","yuv420p",str(clip)]
        run(*cmd)
        records.append(clip)
    listing=out/"cuts.txt"
    listing.write_text("".join(f"file '{p.name}'\n" for p in records))
    result=out/"ice-age-bone-needle-hi-reviewed.mp4"
    run("ffmpeg","-nostdin","-v","error","-y","-f","concat","-safe","1","-i",str(listing),"-i",str(old[0]),
        "-map","0:v:0","-map","1:a:0","-c","copy","-movflags","+faststart",str(result))
    run("ffmpeg","-nostdin","-v","error","-xerror","-i",str(result),"-f","null","-")
    sec=a.ffprobe(result)
    if abs(sec-float(audit["duration"]))>.18:
        raise RuntimeError("Timing changed unexpectedly")
    def audio_hash(which):
        return subprocess.check_output(["ffmpeg","-v","error","-i",str(which),"-map","0:a:0","-c","copy","-f","hash","-hash","sha256","-"]).strip()
    if audio_hash(old[0])!=audio_hash(result):raise RuntimeError("Original Charon audio bytes changed")
    from PIL import Image
    import io
    sheet=Image.new("RGB",(700,498))
    for i,(start,end,_) in enumerate(parts):
        p=subprocess.check_output(["ffmpeg","-v","error","-ss",str((start+end)/48),"-i",str(result),"-frames:v","1","-vf","scale=140:249","-f","image2pipe","-c:v","mjpeg","-"])
        sheet.paste(Image.open(io.BytesIO(p)).convert("RGB"),((i%5)*140,(i//5)*249))
    b=io.BytesIO()
    sheet.save(b,"JPEG",quality=69)
    print("HI_CHARON_REPAIR_CONTACT="+base64.b64encode(b.getvalue()).decode(),flush=True)
    svc=drive_client()
    folder=create_folder(svc,os.environ["GOOGLE_DRIVE_FOLDER_ID"],"Private Hindi Short — Ice Age Bone Needle (Dec 12)")
    if folder!="146ONJ6xWbEzryvGzbU-KNR1CeArnhAQw" or list_children(svc,folder,result.name):
        raise RuntimeError("Preview destination identity mismatch or already exists")
    item=upload_file(svc,folder,result)
    chk=out/"readback.mp4"
    download_media(svc,item["drive_id"],chk)
    sha=hashlib.sha256(result.read_bytes()).hexdigest()
    if hashlib.sha256(chk.read_bytes()).hexdigest()!=sha:raise RuntimeError("Drive digest mismatch")
    print("HI_CHARON_REPAIR_VERIFIED",json.dumps({"id":item["drive_id"],"sha":sha,"seconds":sec,"voice":"Charon","audio_retained":True,"published":False}),flush=True)
if __name__=="__main__":
    main()
