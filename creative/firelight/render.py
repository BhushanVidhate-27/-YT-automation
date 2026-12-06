from pathlib import Path
import json, os, sys, time
sys.path.insert(0, str(Path('creative/new-shorts-dec05').resolve()))
import ancient_image_short as s
import shorts_google_voice as g

lang="en"
manifest=json.loads(Path("creative/firelight/brief.json").read_text())
if manifest.get("delivery") != "artifacts-only":
    raise SystemExit("Expected a review-only brief.")
b=s.brief(manifest["brief"])
if b["language"] != lang:
    raise SystemExit("Draft language did not match the selected job.")
a=Path("new-short-art")
a.mkdir(exist_ok=True)
assert os.environ["ANCIENT_IMAGE_FREE_CONFIRMED"]=="true"
measure=g.measure
def guarded_measure(samples, lines):
    for attempt in range(3):
        try:
            return measure(samples, lines)
        except g.VoiceUnavailable as ex:
            if attempt==2 or not any(str(ex).endswith(str(i)) for i in (500,502,503,504)):raise
            time.sleep(4*(attempt+1))
g.measure=guarded_measure
original_generate=g.generate_full
def directed(lines, language, **kwargs):
    kwargs['performance'] = ('Warm, intimate storyteller, as if talking to one friend after dark. Begin immediately. Slow slightly at the firelight reveal. Read every supplied line verbatim. '
                             'Do not add, omit, paraphrase or repeat any words. Keep the sentence pauses natural and audible.')
    return original_generate(lines, language, **kwargs)
g.generate_full=directed
for i,row in enumerate(b["beats"],1):
    for suffix, direction in (("",row["image_prompt"]),("-cutaway",row["alt_prompt"])):
        target=a/f"{i:02}{suffix}.jpg"
        if target.is_file():
            s.graphic(target.read_bytes())
            continue
        picture=s.graphic(s.model_image(s.prompt(b,{"image_prompt":direction}),os.environ["CLOUDFLARE_ACCOUNT_ID"],os.environ["CLOUDFLARE_API_TOKEN"]))
        temp=target.with_suffix(".tmp")
        picture.save(temp,format="JPEG",quality=93)
        temp.replace(target)
        print(f"SCENE_ART_READY {i}{suffix}",flush=True)
import hashlib
assert len({hashlib.sha256(x.read_bytes()).hexdigest() for x in a.glob("*.jpg")})==2*len(b["beats"])
out=Path("new-short-output")
video=s.render(b,out,a,"Twelve Cloudflare FLUX.1 Schnell illustrations",voice_model="google")
import subprocess
subprocess.run(["ffmpeg","-v","error","-xerror","-i",str(video),"-f","null","-"],check=True)
report_path=out/"report.json"
report=json.loads(report_path.read_text())
assert report["publish_allowed"] is False and 30<=report["duration"]<=60 and report["visual_shots"]==12
report["method"]="12 original model illustrations; fast opening match cut, animated camera, warm Google narration, and burned captions"
report_path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(f"DRAFT_RENDERED_FOR_REVIEW {lang} {b['id']}",flush=True)
