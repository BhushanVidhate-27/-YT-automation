"""Explicit recoverable states for generation only. Never wrap publication."""
import os
import re
import runpy
import sys
from pathlib import Path

class RetryLater(RuntimeError):
    pass

class TransientShortsError(RuntimeError):
    """Known transient pre-publication provider failure, not quota."""


class ReviewRequired(ValueError):
    pass


class SceneRepairPending(ReviewRequired):
    """Only visual rejections remain; all accepted frames are checkpointed."""

def failure_state(error):
    name=type(error).__name__
    if name in ("PromptBlocked","ReviewPending","ReviewRequired","EditorialRecoveryExhausted","EditorialClaimRejected","NarrationTimingError"):
        return "review_required"
    if name == "SceneRepairPending":
        if os.getenv("SHORTS_UNATTENDED") == "true" and os.getenv("SHORTS_SCENE_RETRY_PASS") != "true":
            return "scene_repair"
        return "review_required"
    if name == "ShortsTopicExhausted":
        return "inventory_exhausted"
    if name == "TransientShortsError":
        return "transient"
    if name in ("RetryLater","ImageQuotaExhausted","RequestBudgetReached"):
        return "deferred"
    if re.search(r"\b(?:401|403)\b|credentials missing|access denied|authentication|authorization",str(error).lower()):
        return "credentials_required"
    return "failed"

def provider_action(status):
    if status in (401,403): return "credentials_required"
    if status in (400,422): return "review_required"
    if status in (408,429) or 500<=status<=599: return "deferred"
    return "failed"

def record(state):
    # No exception text, secret or user prompt is written into workflow commands.
    for key,line in (("GITHUB_ENV","PRODUCTION_HOLD="+state),("GITHUB_OUTPUT","state="+state),
                     ("GITHUB_STEP_SUMMARY","Generation state: **"+state+"**. Not delivered; resume the original run after resolving the hold.")):
        target=os.getenv(key)
        if target:
            with open(target,"a",encoding="utf-8") as stream:
                stream.write(line+"\n")
    print("PRODUCTION_HOLD="+state,flush=True)

def execute(script,args):
    original=sys.argv
    try:
        sys.argv=[script,*args]
        runpy.run_path(script,run_name="__main__")
    except Exception as error:
        state=failure_state(error)
        # daily-life metadata discovery is read-only upstream; never infer
        # retryability for other errors based on loose log text.
        if (state == "failed" and os.getenv("SHORTS_UNATTENDED") == "true"
                and script == "manual_pipeline.py" and args in (["discover","es"],["discover","hs"])):
            from urllib.error import URLError
            status = getattr(getattr(error, "resp", None), "status", None)
            if status == 429:
                state = "deferred"
            elif status in (408, 500, 502, 503, 504) or (
                status is None and isinstance(error, (TimeoutError, ConnectionError, URLError))
                and not hasattr(error,"code")
            ):
                state = "transient"
        # Only explicit typed holds are nonfatal; unexpected/auth failures remain red.
        if state not in ("deferred","review_required","transient","inventory_exhausted","scene_repair") or not os.getenv("GITHUB_ENV"):
            raise
        record(state)
        return state
    finally:
        sys.argv=original
    return "complete"

if __name__=="__main__":
    allowed={"documentary_v2.py","shorts_stages.py","manual_pipeline.py","kaggle_image.py"}
    script=sys.argv[1]
    if script not in allowed or (script=="manual_pipeline.py" and sys.argv[2:3] not in (["discover"],["images"],["review"])) or (script=="shorts_stages.py" and sys.argv[2:3] not in (["keyframes"], ["catalog"], ["voice-hi"], ["voice-en"])):
        raise SystemExit("Unsupported generation step")
    execute(script,sys.argv[2:])
