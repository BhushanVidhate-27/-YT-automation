import json,os
from pathlib import Path
from morning_scene_budget import bounded_beats
import documentary_v2 as d
p=json.loads(Path("extra_perfume_script.json").read_text(encoding="utf-8"))
text=p["narration"]
if not 530<=len(text.split())<=820 or not p["source_urls"]:
    raise SystemExit("Invalid authored script draft")
assert len(bounded_beats(["One sentence."]*90,36))==36
def authored(topic):
    if topic != p["title"]: raise ValueError("Wrong topic")
    (d.OUT/"script.json").write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding="utf-8")
    (d.OUT/"script_audit.json").write_text(json.dumps({"source_urls":p["source_urls"],"editorial_status":"REVIEW_REQUIRED"},indent=2),encoding="utf-8")
    return p
d.script=authored
os.environ.update(PUBLISH="false",DOCUMENTARY_TOPIC=p["title"])
d.main()
for name in ("documentary_en.mp4","documentary_hi.mp4","render_report.json","quality_report.json"):
    if not (d.OUT/name).is_file() or not (d.OUT/name).stat().st_size:
        raise SystemExit(f"Missing output {name}")
report=json.loads((d.OUT/"render_report.json").read_text())
print("EXTRA_LONG_DRAFTS_READY",json.dumps({x:report.get(x) for x in ("topic","scenes","english_audio_seconds","hindi_audio_seconds")}),flush=True)
