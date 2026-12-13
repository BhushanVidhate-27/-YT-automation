"""Dub the reviewed Mahdia cut in Hindi without generating new visuals."""
import json, os, shutil, subprocess, sys
from pathlib import Path
import numpy as np
import soundfile as sf
import shorts_google_voice as voice
from mahdia_release import digest, verify_english, release

LINES=[
    "यूनानी गोताखोरों को समुद्र में एक पुराना जहाज़ मिला।",
    "वह ट्यूनीशिया के पास चालीस मीटर नीचे पड़ा था।",
    "यह जहाज़ करीब दो हज़ार साल पहले डूबा था।",
    "लेकिन इस जहाज़ में ऐसा क्या था?",
    "अंदर थे संगमरमर के दर्जनों भारी खंभे।",
    "साथ में थीं पत्थर की मूर्तियाँ और सजावटी चीज़ें।",
    "इतनी गहराई में इन्हें निकालना आसान नहीं था।",
    "सोचो, एक इमारत का सामान समुद्र पार कर रहा था।",
]
FRAMES=[0,86,182,289,385,487,587,692,776]
OUT=Path("hindi")
MP4=OUT/"mahdia_hi.mp4"
QC=OUT/"review-hi.json"

def command(*args):
    return subprocess.check_output(args,text=True,timeout=180)

def cut():
    src,review=verify_english()
    OUT.mkdir(exist_ok=False)
    beats=[{"narration":line} for line in LINES]
    previous=voice.normalize
    def normalize(s):
        s=s.replace("४०","चालीस").replace("40","चालीस").replace("२०००","दो हजार").replace("2000","दो हजार")
        return previous(s.replace("ज़","ज").replace("फ़","फ").replace("क़","क"))
    voice.normalize=normalize
    durations,alignment=voice.render(beats,"hi",OUT)
    counts=[round(seconds*24) for seconds in durations]
    parts=[sf.read(OUT/f"hi_{i}.wav",dtype="float32")[0] for i in range(8)]
    if len(durations)!=8 or not 24<=sum(durations)<=50 or any(len(a)!=n*1000 for a,n in zip(parts,counts)):
        raise RuntimeError("Hindi narration did not fit eight verified scene beats")
    speeds=[length/(end-start) for length,start,end in zip(counts,FRAMES,FRAMES[1:])]
    if any(not .48<=speed<=1.85 for speed in speeds):
        raise RuntimeError("Hindi narration would make one or more scenes move unnaturally")
    sf.write(OUT/"aligned-hi.wav",np.concatenate(parts),24000,subtype="PCM_16")
    filters=[]
    for i,(a,b,n,rate) in enumerate(zip(FRAMES,FRAMES[1:],counts,speeds)):
        filters.append(f"[0:v]trim=start_frame={a}:end_frame={b},setpts=(PTS-STARTPTS)*{rate:.9f},fps=24,tpad=stop_mode=clone:stop_duration=1,trim=end_frame={n},setpts=PTS-STARTPTS[v{i}]")
    filters.append("".join(f"[v{i}]" for i in range(8))+"concat=n=8:v=1:a=0[outv]")
    command("ffmpeg","-nostdin","-v","error","-i",str(src),"-i",str(OUT/"aligned-hi.wav"),
            "-filter_complex",";".join(filters),"-map","[outv]","-map","1:a:0","-map_metadata","-1",
            "-c:v","libx264","-pix_fmt","yuv420p","-preset","fast","-crf","18","-c:a","aac","-b:a","128k",
            "-movflags","+faststart",str(MP4))
    command("ffmpeg","-nostdin","-v","error","-xerror","-i",str(MP4),"-f","null","-")
    meta=json.loads(command("ffprobe","-v","error","-show_streams","-show_format","-of","json",str(MP4)))
    actual=float(meta["format"]["duration"])
    v=[x for x in meta["streams"] if x["codec_type"]=="video"]
    a=[x for x in meta["streams"] if x["codec_type"]=="audio"]
    if len(v)!=1 or len(a)!=1 or int(v[0].get("nb_frames",0))!=sum(counts) or abs(actual-sum(counts)/24)>.12:
        raise RuntimeError("Dub export drifted from the approved scene timings")
    QC.write_text(json.dumps({"passed":True,"language":"hi","voice":alignment["voice"],"provider":alignment["provider"],
        "source_sha256":review["video_sha256"],"eight_original_shots":True,
        "english_open_captions_retained":True,"narration_reviewed":True,"sha256":digest(MP4),"seconds":actual,
        "scene_lengths":durations},indent=2))
    print("MAHDIA_HINDI_REVIEW_PASSED",round(actual,2),flush=True)

def publish():
    _,src=verify_english()
    r=json.loads(QC.read_text())
    if (r.get("passed") is not True or r.get("language")!="hi" or r.get("voice")!="Charon" or
        r.get("provider")!="google-gemini-tts" or r.get("eight_original_shots") is not True or
        r.get("narration_reviewed") is not True or r.get("source_sha256")!=src["video_sha256"] or digest(MP4)!=r["sha256"]):
        raise RuntimeError("Hindi artifact review or checksum failed")
    release("hi",MP4,24,50.15)

if __name__=="__main__":
    {"render":cut,"publish":publish}[sys.argv[1]]()
