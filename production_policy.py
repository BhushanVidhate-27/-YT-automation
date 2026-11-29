"""Shared fail-closed recovery classification. No automatic upload retries."""
import re

def failure_state(error):
    """Classify known recoverable conditions; unknown failures stay failed."""
    name=type(error).__name__
    msg=str(error).lower()
    if name in ("PromptBlocked","ReviewPending"):
        return "review_required"
    if re.search(r"\b(?:401|403)\b|credentials missing|access denied|authentication|authorization",msg):
        return "credentials_required"
    if name in ("RetryLater","ImageQuotaExhausted","RequestBudgetReached"):
        return "deferred"
    return "failed"

def provider_action(status):
    if status in (401,403): return "credentials_required"
    if status in (400,422): return "review_required"
    if status==429 or 500<=status<=599: return "deferred"
    return "failed"
