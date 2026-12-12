"""Private run orchestration only; video and images use existing approved production tools."""
import base64, hashlib, json, os, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path("creative/new-shorts-dec05").resolve()))
import ancient_image_short as a
import shorts_google_voice as g
from drive_handoff import drive_client, create_folder, list_children, upload_file, download_media

BRIEF=json.loads("{\"id\":\"ice-age-bone-needle\",\"language\":\"hi\",\"title\":\"बर्फ़ के ज़माने में लोग कपड़े कैसे सिलते थे?\",\"style\":\"Vertical historical documentary mixed media like the owner’s Uluburun reference: photoreal textured environments and artifacts contrasted with a sparse hand-drawn black stick character with a pale round face, two oval black eyes, simple outlines, no eyebrows. Rich contrast, deep blue night and warm torch gold, organic grain, believable shadows, shallow depth of field for inserts. Tight shot composition and a single focal action. No text, no watermark, no infographic borders or progress bar.\",\"sources\":[{\"id\":\"smithsonian-needles\",\"url\":\"https://humanorigins.si.edu/evidence/behavior/making-clothing/bone-and-ivory-needles\"}],\"beats\":[{\"narration\":\"स्टील की सुई तो देखी है। पर हड्डी की सुई?\",\"image_prompt\":\"Macro closeup on a steel needle and a pale bone sewing needle side by side on a dark museum tabletop. Both real size, two small needles; an eyeless sewing pin is not acceptable. One tiny side-lit eye hole in the bone.\",\"alt_prompt\":\"Extreme macro revealing the eye hole of the pale polished bone needle, on charcoal gray slate, tactile chipped texture, shallow focus, no character, no text.\",\"sources\":[\"smithsonian-needles\"]},{\"narration\":\"चीन की एक गुफा में ऐसी सुइयाँ मिलीं। कुछ करीब तीस हज़ार साल पुरानी हैं।\",\"image_prompt\":\"Wide angle view from just inside an ancient limestone shelter in northeastern Asia; thin winter snow outside, shadowed stone and natural hazy sunlight. A subtle animated stick figure at the edge, no modern objects.\",\"alt_prompt\":\"Museum-style detail of three slender archaeological bone needles on neutral slate, small drilled eye holes near the blunt end, simple plausible reconstruction, no label or human figure.\",\"sources\":[\"smithsonian-needles\"]},{\"narration\":\"नोक चमड़े में जाती थी। और इस छोटे से छेद से धागा निकलता था।\",\"image_prompt\":\"Close-up of two leather-clad stick figure hands holding a pale pointed bone sewing needle with brown sinew thread, aligned above two modest animal-hide edges, readable focal point.\",\"alt_prompt\":\"Macro cutaway where the point of a slender bone needle passes through the edge of a tan hide. The thread is visible through a single small eye near the blunt end. No extra hands, no metal needle.\",\"sources\":[\"smithsonian-needles\"]},{\"narration\":\"इस तरह अलग टुकड़े जुड़ते थे। और शरीर पर ठीक बैठने वाले गर्म कपड़े बन सकते थे।\",\"image_prompt\":\"Medium view of a seated stick figure sewing two hide panels by orange firelight in a cave, across the knee, pale head and black simple features, repeated character model.\",\"alt_prompt\":\"Wider shot of the same pale round-head stick figure wearing a fitted stitched hide winter coat outside the cave, blue mountain snow silhouette behind, visible stitching, no modern clothes.\",\"sources\":[\"smithsonian-needles\"]},{\"narration\":\"कपड़े अक्सर मिट्टी में गल जाते हैं। पर ये छोटी सुइयाँ बता गईं कि लोग उन्हें कैसे सिलते थे।\",\"image_prompt\":\"Macro detail of a seam and closely spaced stitches in a warm leather garment, shallow focus, mellow torch glow and physical grain.\",\"alt_prompt\":\"Final close-up of a single archaeological pale bone needle with tiny drilled eye, isolated on charcoal stone and lit from one side, sharp point at the other end, no props or text.\",\"sources\":[\"smithsonian-needles\"]}]}")
def main():
    if os.getenv("ANCIENT_IMAGE_FREE_CONFIRMED")!="true" or os.getenv("GOOGLE_TTS_VOICE_HI")!="Charon":
        raise RuntimeError("Owner-approved free lane and exact voice required")
    b=a.brief(BRIEF)
    lines=[o["narration"] for o in b["beats"]]
    performance=("Read immediately, no drawn-out onset. Conversational native Hindi at about 155 words/minute. "
        "Use 0.12 to 0.25 second pauses inside a visual beat and 0.25 to 0.38 between beats. "
        "A slightly clearer pause is allowed just before the tiny-hole reveal. Do not invent words or read any directions.")
    pcm,model,voice=g.generate_full(lines,"hi",minimum_seconds=22,maximum_seconds=41,performance=performance)
    if voice!="Charon" or model!="gemini-3.8-flash-lite-tts":
        raise RuntimeError("Voice does not match approved Metal Biscuits model")
    alignment=g.measure(pcm,lines)
    chunks,bounds=g.split_aligned(pcm,lines,alignment)
    exact=[]
    timings=[]
    for i,(part,row) in enumerate(zip(chunks,alignment["scenes"])):
        # Only remove measured leading and trailing silence. Keep consonant margins.
        start=max(0,int((float(row["start"])-bounds[i]-.09)*g.RATE))
        end=min(len(part),int((float(row["end"])-bounds[i]+.10)*g.RATE))
        section=part[start:end]
        if not 1.3<=len(section)/g.RATE<=8.7 or np.max(np.abs(section))<.01:
            raise RuntimeError("Narration failed short-beat duration check")
        exact.append(section)
        timings.append(round(len(section)/g.RATE,3))
    if not 24<=sum(timings)<=41:
        raise RuntimeError("Narration did not match the fast Short pacing envelope")
    print("VOICE_MEASURED",json.dumps({"voice":voice,"model":model,"beat_seconds":timings,"headroom_ms":90}),flush=True)
    pending=iter(exact)
    def approved_voice(_brief,_work):
        def speak(_text,path):
            path.write_bytes(g.wav_bytes(next(pending)))
        return speak,{"provider":"Google Gemini TTS","voice":voice,"model":model}
    a.google_voice=approved_voice
    assets=Path("hi-charon-art")
    assets.mkdir()
    for i,row in enumerate(b["beats"],1):
        for suffix,k in (("","image_prompt"),("-cutaway","alt_prompt")):
            im=a.graphic(a.model_image(a.prompt(b,{"image_prompt":row[k]}),
                        os.environ["CLOUDFLARE_ACCOUNT_ID"],os.environ["CLOUDFLARE_API_TOKEN"]))
            im.save(assets/f"{i:02}{suffix}.jpg",quality=93)
            print("ART_VERIFIED",i,suffix,flush=True)
    if len({hashlib.sha256(x.read_bytes()).hexdigest() for x in assets.glob("*.jpg")})!=10:
        raise RuntimeError("Incomplete or duplicate shot assets")
    out=Path("hi-charon-preview")
    video=a.render(b,out,assets,"Cloudflare FLUX.1 Schnell original cinematic illustrations",voice_model="google")
    review=json.loads((out/"report.json").read_text())
    if not 25<=review["duration"]<=43 or review["visual_shots"]!=10 or review["publish_allowed"]:
        raise RuntimeError("Private draft timing, visual or publication gate did not pass")
    subprocess.run(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(video),"-f","null","-"],check=True)
    board=out/"contact.jpg"
    subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",str(video),"-vf","fps=1/4,scale=108:192,tile=5x2","-frames:v","1","-q:v","5",str(board)],check=True)
    print("HI_CHARON_CONTACT="+base64.b64encode(board.read_bytes()).decode(),flush=True)
    svc=drive_client()
    folder=create_folder(svc,os.environ["GOOGLE_DRIVE_FOLDER_ID"],"Private Hindi Short — Ice Age Bone Needle (Dec 12)")
    if list_children(svc,folder,video.name):
        raise RuntimeError("A prior draft must be reconciled first")
    item=upload_file(svc,folder,video)
    local=Path("verified-private-hi.mp4")
    download_media(svc,item["drive_id"],local)
    sha=hashlib.sha256(video.read_bytes()).hexdigest()
    if hashlib.sha256(local.read_bytes()).hexdigest()!=sha:
        raise RuntimeError("Private Drive readback did not match")
    print("HI_CHARON_PRIVATE_VERIFIED",json.dumps({"id":item["drive_id"],"folder":folder,"sha":sha,"seconds":review["duration"],"voice":voice,"model":model,"shots":10,"published":False}),flush=True)

if __name__=="__main__":
    main()
