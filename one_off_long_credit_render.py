import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

from one_off_long_credit_plan import make_plan

ROOT = Path(__file__).resolve().parent
TRIGGER = ROOT / "ops/dec05-long-draft-release.json"
PLAN = ROOT / "reviewed-plan/nightly-long-plan.json"
BATCH = ROOT / "credit-batch"
PUBLIC_NEVER = {"PUBLISH":"false","IMAGE_PROVIDER":"cloudflare","EXPLAINER_MODE":"true","CREDIT_BATCH_STRICT":"true"}

def main():
    trigger = json.loads(TRIGGER.read_text(encoding="utf-8"))
    assert trigger == {"plan_run": 47538105112, "scope": "private-drafts", "batch": "dec05-v1"}
    reviewed = json.loads(PLAN.read_text(encoding="utf-8"))
    if reviewed != make_plan():
        raise ValueError("The render queue differs from the plan already shared")
    BATCH.mkdir(exist_ok=False)
    status = {"completed": [], "state": "running"}
    def save():
        (BATCH / "batch-status.json").write_text(json.dumps(status, indent=2, ensure_ascii=False),encoding="utf-8")
    limit=time.monotonic()+270*60
    for i, row in enumerate(reviewed, 1):
        episode = BATCH / str(i).zfill(2)
        (episode / "output").mkdir(parents=True)
        (episode / "output/discovery.json").write_text(json.dumps({"research":{"topic":row["topic"],"original_angle":row["research_focus"],"research_questions":[row["research_focus"],"Distinguish archaeological evidence from illustrative reconstruction."]}},ensure_ascii=False),encoding="utf-8")
        status["current"]=row["topic"]
        save()
        print(f"BEGIN {i:02d} | {row['topic']}",flush=True)
        env={**os.environ, **PUBLIC_NEVER, "DOCUMENTARY_TOPIC":row["topic"]}
        try:
            remaining=limit-time.monotonic()
            if remaining<60: raise TimeoutError
            result=subprocess.run([sys.executable,"-u",str(ROOT/"documentary_v2.py")],cwd=episode,env=env,timeout=remaining)
            if result.returncode:
                status.update(state="stopped",stop="workflow step returned an error",exit_code=result.returncode)
                save()
                return result.returncode
            src=episode/"output"
            expected=["documentary_en.mp4","documentary_hi.mp4","captions_en.srt","captions_hi.srt","quality_report.json","render_report.json","script.json"]
            if any(not (src/name).is_file() or not (src/name).stat().st_size for name in expected):
                status.update(state="stopped",stop="completion checks found missing output")
                save()
                return 1
            dest=BATCH/"completed"/episode.name
            dest.mkdir(parents=True)
            for name in expected:
                shutil.move(src/name,dest/name)
            for path in [*src.glob("thumbnail_*"),*src.glob("*scene_review*"),src/"script_audit.json"]:
                if path.is_file(): shutil.copy2(path,dest/path.name)
            status["completed"].append({"slot":episode.name,"title":row["topic"],"languages":["en","hi"]})
            del status["current"]
            save()
            shutil.rmtree(episode)
            print(f"PASS {i:02d} | {row['topic']}",flush=True)
        except TimeoutError:
            status.update(state="stopped",stop="runner safety time limit")
            save()
            return 1
        except subprocess.TimeoutExpired:
            status.update(state="stopped",stop="runner safety time limit")
            save()
            return 1
    status["state"]="queue-complete"
    save()
    return 0
if __name__ == "__main__":
    sys.exit(main())
