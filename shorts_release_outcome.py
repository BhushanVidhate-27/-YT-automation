"""CI outcome contract: a public Shorts job must verify a YouTube receipt."""
import json
import os
from pathlib import Path
import re


def confirmed_public_url(receipt_path, *, hold="", publish_outcome=""):
    if hold and hold!="already_published":
        raise ValueError(f"Not published: {hold}. Resume the original checkpoint.")
    if hold!="already_published" and publish_outcome!="success":
        raise ValueError("Not published: the public delivery step did not succeed.")
    try:
        receipt=json.loads(Path(receipt_path).read_text(encoding="utf-8"))
    except (OSError,ValueError) as exc:
        raise ValueError("Not published: no readable YouTube receipt.") from exc
    if not isinstance(receipt,dict):
        raise ValueError("Not published: invalid YouTube receipt.")
    video_id=receipt.get("id")
    if not isinstance(video_id,str) or not re.fullmatch(r"[A-Za-z0-9_-]{11}",video_id):
        raise ValueError("Not published: invalid YouTube video ID.")
    url="https://www.youtube.com/watch?v="+video_id
    if receipt.get("privacy")!="public" or receipt.get("url")!=url:
        raise ValueError("Not published: receipt does not confirm the public YouTube video.")
    return url


if __name__=="__main__":
    try:
        url=confirmed_public_url("short_output/manual_published.json",
                                hold=os.getenv("PRODUCTION_HOLD",""),
                                publish_outcome=os.getenv("PUBLISH_STEP_OUTCOME",""))
    except ValueError as exc:
        raise SystemExit(str(exc)) from None
    print("Confirmed public Shorts outcome: "+url)
