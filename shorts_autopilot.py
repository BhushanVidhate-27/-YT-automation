"""Fail-closed state contract for unattended Shorts, using GitHub Actions only."""
import os
from pathlib import Path
import sys

from shorts_release_outcome import confirmed_public_url

RECEIPT = Path("short_output/manual_published.json")
HOLD_NAMES = {"review_required", "deferred", "transient", "inventory_exhausted", "scene_repair", "credentials_required"}


def lane_outcome(receipt, hold="", publish="", cache="", has_checkpoint=False):
    if hold in HOLD_NAMES:
        if publish != "skipped":
            raise ValueError("Unexpected upload status; no automatic retry")
        if hold in ("transient", "scene_repair") and (cache != "success" or not has_checkpoint):
            raise ValueError("Pre-upload recovery requested, but verified checkpoint is missing")
        return hold, None
    return "published", confirmed_public_url(receipt, hold=hold, publish_outcome=publish)


def lane_final(first, retry):
    if first in ("published", "review_required", "deferred", "inventory_exhausted", "credentials_required"):
        return first
    if first in ("transient", "scene_repair"):
        if retry in ("published", "review_required", "deferred", "inventory_exhausted", "credentials_required"):
            return retry
        return "retry exhausted" if retry in ("transient", "scene_repair") else "retry blocked or failed"
    return "not run or unknown failure"


def emit_lane():
    state, url = lane_outcome(
        RECEIPT, hold=os.getenv("PRODUCTION_HOLD", ""),
        publish=os.getenv("PUBLISH_STEP_OUTCOME", ""),
        cache=os.getenv("RECOVERY_SAVE_OUTCOME", ""),
        has_checkpoint=Path("short_output/stage_identity.json").is_file(),
    )
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as out:
        out.write(f"state={state}\n")
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        summary.write(f"Shorts outcome: **{state}**\n")
        if url:
            summary.write(f"[Verified public Short]({url})\n")


def summarize():
    en = lane_final(os.getenv("EN_FIRST"), os.getenv("EN_RETRY"))
    hi = lane_final(os.getenv("HI_FIRST"), os.getenv("HI_RETRY"))
    summary = f"English: **{en}**\n\nHindi: **{hi}**\n"
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as out:
        out.write(summary)
    return 0 if en == hi == "published" else 1


if __name__ == "__main__":
    command = sys.argv[1:]
    if command == ["lane"]:
        emit_lane()
    elif command == ["summary"]:
        sys.exit(summarize())
    else:
        sys.exit("Unknown Shorts autopilot command")
