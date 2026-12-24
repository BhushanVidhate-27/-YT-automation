"""Single fictional story, Cloudflare-generated art only. Preview-only; no uploads."""
from pathlib import Path
import argparse, json, os, wave, hashlib, subprocess
from PIL import Image
import numpy as np
import shorts_bilingual as shorts
import shorts_production as production
import reference_video as refs
import captioning as captions
import shorts_caption_styles as styles
OUT=Path("village_preview")
TITLE="The Village That Never Walks (Fiction)"
NARR=[
"In this village, nobody walks—not even at midnight.",
"At sunrise, the baker sprints with a basket of warm bread.",
"The mail carrier races behind, tossing letters through open doors.",
"But here's the strange part: nobody looks tired.",
"At noon, even the mayor runs meetings, chasing papers down the street.",
"And after dark, lanterns bob as the whole village keeps moving.",
"One child finally stops and asks, ‘What happens if we slow down?’",
"The village falls silent. Then one tiny bell rings.",
"Everyone stops for one breath—and realizes they can hear the river.",
"Then the bell rings again, and every foot starts pounding.",
"Would you keep running? Watch again and spot who never stopped."
]
DURS=[4,6,6,6,6,6,6,3,6,5,5]
SCENES=[
"Extreme low-angle closeup of two running shoes slamming a dusty cobblestone lane, visible flying dust and lively kinetic perspective, no faces, cropped legs, shoe fronts point toward the right",
"Side tracking composition of cheerful stout baker with white baker cap and golden apron, full body in convincing mid-sprint, carrying wicker basket of visible warm crusty loaves, golden sunrise and colorful village shopfronts",
"Blue-capped mail carrier in blue outfit races along the same village street flinging white envelopes toward open front doors where delighted villagers reach for them",
"Medium close view of three joyful villagers sprinting in the same direction, open happy faces, windblown clothing, exaggerated leg movement and friendly expressions; no fatigue",
"The fictional mayor wearing a plum waistcoat and neat hat runs down street holding a clipboard, chasing a few flying loose sheets, bright noon sun and playful wind",
"Wide evening street viewed at an angle, running villagers holding small glowing lanterns that bob at hip level, beautiful ink-blue sky with warm shop windows; natural silhouettes",
"A young child in red jacket freezes mid-street and looks around with curiosity, both feet firmly planted; other colorful villagers run past in motion-blurred silhouettes, contrast of stillness versus movement",
"Close-up of a small brass bell suspended in a wooden frame at dusk, visible clapper swinging, still village in softly defocused background; no text",
"Wide tranquil riverbank seen from village path: same cast standing calmly for one breath, facing a flowing blue river, gently moving grass, moonlight reflected across the water, no sprinting",
"Match-cut to same running shoes from opening, pounding the cobblestones toward right, fresh dust and purposeful forward movement",
"The whole colorful village crowd mostly frozen mid-street, same distinctive child, baker, mail carrier and mayor, one tiny lantern-bearing runner still running in the midground, easy visual puzzle"
]
BIBLE=("Original high-quality hand-drawn 2D cartoon illustration, classic storybook village with "
"colorful painted buildings and cobbled street, expressive round heads with thin dark outlines, "
"cinematic compositions, warm textured painterly color, consistent recurring cast: golden-apron baker, "
"blue-uniform mail carrier, plum-waistcoat mayor, red-jacket child, and lantern bearer. "
"Vertical 9:16, keep focal subjects centered away from top and lower interface edges. No lettering, "
"logos, watermarks, speech bubbles or captions in generated image. Fictional story, not real footage.")
STYLE_SCRIPT={"title":TITLE,"visual_bible":BIBLE,"beats":[{"narration":n,"action":s,"image_prompt":s} for n,s in zip(NARR,SCENES)]}
def run(*args):return shorts.run(*args)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(name,data):
 (OUT/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8")
def art():
 OUT.mkdir(exist_ok=True)
 shorts.validate_script(STYLE_SCRIPT,"en")
 if not os.getenv("CLOUDFLARE_ACCOUNT_ID") or not os.getenv("CLOUDFLARE_API_TOKEN"):
  raise RuntimeError("Existing English Cloudflare credentials missing")
 anchor=OUT/"cast_anchor.jpg"
 if not anchor.exists():
  production.make_keyframe("Full-body group portrait of all five recurring fictional characters standing together on a colorful storybook village street, with simple distinct silhouettes and matched clothing. ",BIBLE,anchor)
 anchors=[("image/jpeg",anchor.read_bytes())]
 manifest=[]
 for i,prompt in enumerate(SCENES):
  f=OUT/f"scene_{i:02}.png"
  if not f.exists():
   b=refs.cloudflare_reference_image(BIBLE+" "+prompt,anchors,"portrait")
   refs.check_image(b)
   f.write_bytes(b)
  with Image.open(f) as im:
   im.verify()
  manifest.append({"scene":i,"provider":"Cloudflare Workers AI flux-2-klein-4b","path":f.name,"sha256":sha(f),"prompt":prompt})
  print("Cloudflare illustration",i+1,"of",len(SCENES),flush=True)
 save("image_manifest.json",{"anchor":{"model":"flux-1-schnell","sha256":sha(anchor)},"scenes":manifest,"no_procedural_fallback":True})
 save("script_en.json",STYLE_SCRIPT)
def voice():
 from shorts_pipeline import synthesize,RATE
 import soundfile as sf
 raws=[OUT/f"voice_{i}.wav" for i in range(len(NARR))]
 if any(not p.exists() for p in raws):
  for path,samples in zip(raws,synthesize(STYLE_SCRIPT["beats"],lang="en"),strict=True):
   sf.write(path,samples,RATE)
 files=[]
 for i,(raw,seconds) in enumerate(zip(raws,DURS)):
  out=OUT/f"narration_{i}.wav"
  tempo=max(1.0,shorts.duration(raw)/(seconds-.12))
  if tempo>1.8:raise RuntimeError("Narration too fast; needs review, not truncated")
  run("ffmpeg","-v","error","-y","-i",str(raw),"-af",f"atempo={tempo:.8f},apad,atrim=duration={seconds}","-ar","24000","-ac","1","-c:a","pcm_s16le",str(out))
  files.append(out)
 ls=OUT/"voice_concat.txt";ls.write_text("\n".join("file '"+p.name+"'" for p in files))
 run("ffmpeg","-v","error","-y","-f","concat","-safe","0","-i",str(ls),"-c:a","pcm_s16le",str(OUT/"narration_en.wav"))
def render(native=False):
 manifest=json.loads((OUT/"image_manifest.json").read_text())
 pics=[OUT/r["path"] for r in manifest["scenes"]]
 if len(pics)!=len(NARR) or any(sha(p)!=r["sha256"] for p,r in zip(pics,manifest["scenes"])):raise ValueError("Locked images missing or changed")
 motion={}
 if native:
  import kaggle_motion
  plan=[{"single_action":s} for s in SCENES]
  # One 4-second opening shot, one bounded private job; no retry.
  motion=kaggle_motion.generate(pics,plan,[0],OUT/"kaggle_motion",portrait=True)
  if not motion:raise RuntimeError("Kaggle did not deliver native motion; base image-model preview remains available")
 clips=[]
 for i,(img,secs) in enumerate(zip(pics,DURS)):
  out=OUT/f"shot_{i:02}.mp4"
  if native and i in motion:
   import kaggle_motion
   if not kaggle_motion.render(motion[i],out,secs,{"width":720,"height":1280,"fps":24}):
    raise RuntimeError("Native motion did not match shot duration")
  elif not out.exists() or not native:
   refs.ken_burns(img,out,secs,orientation="portrait",direction=(-1 if i%2 else 1))
  shorts.motion_check(out);clips.append(out)
 srt=OUT/"captions_en.srt";captions.save_srt(NARR,DURS,srt);captions.validate_srt(srt,sum(DURS))
 ass=OUT/"captions_en.ass";styles.write_styled_captions(srt,ass,lang="en",profile="punchline",title=TITLE)
 ls=OUT/"concat_en.txt";ls.write_text("\n".join("file '"+p.name+"'" for p in clips))
 target=OUT/("village-kaggle-preview.mp4" if native else "village-cloudflare-preview.mp4")
 shorts.encode_short_delivery(ls,OUT/"narration_en.wav",srt,target,styled_captions=ass)
 production.verify_final(target,sum(DURS))
 save("native_report.json" if native else "preview_report.json",{"fiction":True,"duration":sum(DURS),"images":"Cloudflare only","native_motion_scenes":list(motion),"camera_motion_scenes":[i for i in range(len(pics)) if i not in motion],"technical_qa":"pass","editorial_review":"pending human visual review","publish":False})
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("phase",choices=["art","voice","render","native"]);a=p.parse_args()
 if a.phase=="art":art()
 elif a.phase=="voice":voice()
 else:render(a.phase=="native")
