"""Isolated validation only. No YouTube publication code."""
from pathlib import Path
import hashlib
import json
import os
import sys

root=Path("short_output")

def main():
    if sys.argv[1] == "summary":
        results={}
        for lane in ("EN","HI"):
            first=os.getenv(lane+"_FIRST") or "blocked"
            results[lane]=(os.getenv(lane+"_RETRY") or "retry blocked") if first=="transient" else first
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as summary:
            summary.write("Preview-only validation: "+str(results)+"\n")
        return 0 if set(results.values())=={"preview_passed"} else 1
    code=os.environ["SHORTS_PREVIEW_CODE"]
    hold=os.getenv("PRODUCTION_HOLD","")
    if hold:
        if hold not in {"transient","deferred","review_required","inventory_exhausted","scene_repair","credentials_required"}:
            raise ValueError("Unrecognized validation hold")
        if hold in ("transient","scene_repair") and (os.getenv("RECOVERY_SAVE_OUTCOME")!="success" or not (root/"stage_identity.json").is_file()):
            raise ValueError("No safe checkpoint for preview retry")
        state=hold
    else:
        report=json.loads((root/"manual_release_review.json").read_text())
        movie=root/("short_"+{"es":"en","hs":"hi"}[code]+".mp4")
        with movie.open("rb") as inp:
            digest=hashlib.file_digest(inp,"sha256").hexdigest()
        if (report.get("passed") is not True or report.get("code")!=code
                or report.get("run_id")!=os.environ["GITHUB_RUN_ID"] or report.get("video_sha256")!=digest):
            raise ValueError("No current approved preview")
        state="preview_passed"
    print("Preview-only outcome: "+state)
    with open(os.environ["GITHUB_OUTPUT"],"a",encoding="utf-8") as out:
        out.write("state="+state+"\n")
    return 0

if __name__=="__main__":
    sys.exit(main())
