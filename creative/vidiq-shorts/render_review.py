from pathlib import Path
import json, os, sys, time
sys.path.insert(0, str(Path('creative/new-shorts-dec05').resolve()))
import ancient_image_short as s
import shorts_google_voice as g

lang=sys.argv[1]
p=Path(__file__).parent
manifest=json.loads(Path("ops/vidiq-shorts-review.json").read_text())
if manifest.get("delivery") != "artifacts-only" or set(manifest.get("briefs", {})) != {"en", "hi"}:
    raise SystemExit("Expected two review-only briefs.")
b=s.brief(manifest["briefs"][lang])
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
    kwargs['performance'] = ('Warm and matter of fact. Read every supplied line verbatim, including the name Hero of Alexandria. '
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
assert len({hashlib.sha256(x.read_bytes()).hexdigest() for x in a.glob("*.jpg")})==8
out=Path("new-short-output")
s.render(b,out,a,"Eight Cloudflare FLUX.1 Schnell illustrations",voice_model="google")
print(f"DRAFT_RENDERED_FOR_REVIEW {lang} {b['id']}",flush=True)
