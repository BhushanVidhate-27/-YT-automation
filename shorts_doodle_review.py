"""Measure decoded actual video, save visual contact sheets for human review."""
import json, subprocess
import numpy as np
from PIL import Image, ImageDraw
def review(out,timelines):
    report={}
    for lang in ("en","hi"):
        file=out/f"short_{lang}.mp4"
        raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(file),"-vf","fps=4,scale=180:320","-pix_fmt","rgb24","-f","rawvideo","-"],timeout=120)
        frames=np.frombuffer(raw,dtype=np.uint8).reshape(-1,320,180,3)
        if len(frames)<96: raise ValueError("Too few decoded frames")
        region=frames[:,65:235,12:168].astype(np.float32)
        delta=np.abs(np.diff(region,axis=0)).mean(axis=(1,2,3))
        active=float(np.mean(delta>.25))
        ink=(region.mean(axis=3)<150).mean(axis=(1,2))
        # Motion measurement excludes titles and burned-in bottom captions.
        if active<.25 or np.quantile(ink,.75)<.007: raise ValueError("Insufficient drawing motion or content")
        durations=timelines[lang]; start=0; rows=[]
        sheet=Image.new("RGB",(180*3,340*len(durations)),"white");d=ImageDraw.Draw(sheet)
        for i,seconds in enumerate(durations):
            idx=[min(len(frames)-1,round((start+seconds*x)*4)) for x in (.15,.50,.85)]
            local=delta[max(0,round(start*4)):min(len(delta),round((start+seconds)*4)-1)]
            if len(local)<3 or float(np.max(local))<.3: raise ValueError(f"Static beat {lang}:{i}")
            for col,j in enumerate(idx): sheet.paste(Image.fromarray(frames[j]),(180*col,340*i))
            d.text((4,340*i+322),f"Beat {i+1} | {start:.1f}s",fill="black")
            rows.append({"beat":i+1,"peak_motion":round(float(np.max(local)),3),"active_fraction":round(float(np.mean(local>.25)),3)})
            start+=seconds
        sheet.save(out/f"visual_review_{lang}.jpg",quality=90)
        report[lang]={"decoded_frames":len(frames),"active_motion_fraction":round(active,3),"beats":rows,"semantic_review":"pending human inspection"}
    (out/"visual_review.json").write_text(json.dumps(report,indent=2))
