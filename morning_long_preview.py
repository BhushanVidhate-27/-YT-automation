import json, shutil, os, subprocess, sys
from pathlib import Path
from morning_scene_budget import bounded_beats
checkpoint=Path("checkpoint")
man=list(checkpoint.rglob("batch-status.json"))
arts=list(checkpoint.rglob("section_05.json"))
topic="How Did Ancient People Cook Without Pots?"
if len(man)!=1 or len(arts)!=1:
    raise SystemExit("Checkpoint missing")
prior=json.loads(man[0].read_text())
if prior.get("current")!=topic or prior.get("completed")!=[]:
    raise SystemExit("Wrong episode checkpoint")
prior_dir=arts[0].parent
out=Path("output")
out.mkdir(exist_ok=False)
for name in ["discovery.json"]+[f"section_{i:02d}.json" for i in range(1,6)]:
    shutil.copy2(prior_dir/name,out/name)
test=["One short sentence."]*90
assert len(bounded_beats(test,40))==40 and " ".join(bounded_beats(test,40))==" ".join(test)
os.environ.update(PUBLISH="false",DOCUMENTARY_TOPIC=topic)
subprocess.run([sys.executable,"-u","documentary_v2.py"],check=True)
for name in ("documentary_en.mp4","documentary_hi.mp4","render_report.json","quality_report.json"):
    if not (out/name).is_file() or not (out/name).stat().st_size:
        raise SystemExit(f"Missing output {name}")
report=json.loads((out/"render_report.json").read_text())
print("MORNING_LONG_DRAFTS_READY",json.dumps({x:report.get(x) for x in ("topic","scenes","english_audio_seconds","hindi_audio_seconds")}),flush=True)
