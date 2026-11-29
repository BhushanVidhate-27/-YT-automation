"""Conservative per-episode allowance for aesthetic-only image imperfections."""
import os

CHECKS = ("context_match", "required_action_present", "historically_plausible",
          "no_watermark", "no_readable_text_artifact", "no_severe_artifact",
          "safe", "usable")
SCHEMA = {"type": "object", "properties": {
    **{key: {"type": "boolean"} for key in CHECKS},
    "minor_only": {"type": "boolean"},
    "evidence": {"type": "string"}},
    "required": [*CHECKS, "minor_only", "evidence"]}

def enabled():
    return os.getenv("ALLOW_ADJUSTED_IMAGES") == "true"

def budget(total):
    # Floor, never round up beyond ten percent.
    return max(0, total // 10)

def used(rows, exclude=None):
    return sum(1 for key, row in rows.items() if key != str(exclude)
               and isinstance(row, dict) and row.get("adjusted") is True
               and row.get("passed") is True)

def valid(result):
    return (isinstance(result, dict)
            and all(result.get(key) is True for key in (*CHECKS, "minor_only"))
            and isinstance(result.get("evidence"), str)
            and bool(result["evidence"].strip()))

def review(ask, meaning, path, prior, rows, index, total):
    if not enabled() or used(rows, index) >= budget(total):
        return None
    # Invalid or safety-related reviews never reach this path.
    if not isinstance(prior, (tuple, list)) or len(prior) != 2:
        return None
    defects = [item for item_review in prior for item in item_review.get("defects", [])]
    if any(item.get("category") == "safety" for item in defects):
        return None
    rules = ("Inspect this exact image against the scene. Accept only minor aesthetic "
             "imperfections, not a different subject/action, historical error, watermark, "
             "readable text artifact, severe distortion, unsafe or unusable content. "
             "Answer every boolean explicitly; false for any uncertainty. "
             "Evidence must describe visible scene and explain any earlier defect allegation "
             "that is not actually present. Never waive a real material defect.")
    import json
    result = ask(rules, meaning + "\nEarlier observations (verify, do not assume): " +
                 json.dumps(defects, ensure_ascii=False), [path], schema=SCHEMA)
    if not valid(result):
        return None
    # Any concrete prior defect allegation requires a second independent affirmative check.
    if defects:
        other = ask(rules + " Independently inspect the image; do not assume prior conclusions.",
                    meaning + "\nEarlier observations: " + json.dumps(defects, ensure_ascii=False),
                    [path], schema=SCHEMA)
        if not valid(other):
            return None
        return {"checks": [result, other], "prior_reviews": list(prior)}
    return {"checks": [result], "prior_reviews": list(prior)}
