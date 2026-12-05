from pathlib import Path
import json, os, sys, time
import ancient_image_short as s
import shorts_google_voice as g

lang=sys.argv[1]
p=Path(__file__).parent
marker=json.loads(Path("ops/new-shorts-dec05.json").read_text())
assert marker=={"episodes":["roman-road-mile-marker","harappan-stone-weights"],"delivery":"artifacts-only"}
b=s.brief(json.loads((p/f"{lang}.json").read_text()))
assert b["language"]==lang and b["id"] in marker["episodes"]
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
for i,row in enumerate(b["beats"],1):
    target=a/f"{i:02}.jpg"
    if target.is_file():
        s.graphic(target.read_bytes())
        continue
    pic=s.graphic(s.model_image(s.prompt(b,row),os.environ["CLOUDFLARE_ACCOUNT_ID"],os.environ["CLOUDFLARE_API_TOKEN"]))
    temp=target.with_suffix(".tmp")
    pic.save(temp,format="JPEG",quality=93)
    temp.replace(target)
    print(f"SCENE_ART_READY {i}",flush=True)
out=Path("new-short-output")
s.render(b,out,a,"Cloudflare FLUX.1 Schnell illustrations",voice_model="google")
print(f"DRAFT_RENDERED_FOR_REVIEW {lang} {b['id']}",flush=True)
