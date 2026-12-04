"""Bounded Shorts experiment policy; no LLM, secrets or upload side effects."""
import argparse
from collections import Counter
from datetime import date, datetime, timedelta
import json
import math
import random
import re
from statistics import median
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
ARMS = ("odd_visual", "instant_problem", "bad_choice")
DAYS = 3
LAG = 3
MIN_ENGAGED = 100
MIN_BASELINES = 3
VIDEO = re.compile(r"[A-Za-z0-9_-]{11}\Z")
METRICS = ("views", "engagedViews", "averageViewPercentage", "likes", "shares")


def bounds(published):
    instant = datetime.fromisoformat(published.replace("Z", "+00:00"))
    if instant.tzinfo is None:
        raise ValueError("publication timestamp requires a time zone")
    first = instant.astimezone(PT).date() + timedelta(days=1)
    return first, first + timedelta(days=DAYS - 1)


def percentile_rows(row):
    if row is None:
        return None
    if any(type(row.get(x)) not in {int, float} or not math.isfinite(row[x])
           or row[x] < 0 for x in METRICS):
        raise ValueError("missing or invalid comparable metrics")
    views, engaged, watched, likes, shares = (row[x] for x in METRICS)
    if any(int(v) != v for v in (views, engaged, likes, shares)) or engaged > views or likes > views:
        raise ValueError("invalid count or incompatible report definitions")
    return views, engaged, watched, 100 * (likes + shares) / max(engaged, 1)


def verify_row(item, rows, as_of):
    first, last = bounds(item["published_at"])
    if as_of < last + timedelta(days=LAG):
        return None
    r = rows.get(item["id"])
    if not r or r.get("from") != first.isoformat() or r.get("to") != last.isoformat():
        return None
    if r.get("complete") is not True:
        return None
    return percentile_rows(r.get("metrics"))


def evaluate(registry, observations, as_of, *, seed=4):
    items = registry["videos"]
    if not isinstance(items, list) or len(items) > 100:
        raise ValueError("register at most 100 explicitly selected Shorts")
    ids = set()
    channel = registry["channel"]
    language = registry["language"]
    if not isinstance(channel, str) or not re.fullmatch(r"UC[A-Za-z0-9_-]{22}", channel) or language not in {"en", "hi"}:
        raise ValueError("configure a verified channel ID and language")
    baseline, trials = [], []
    for v in items:
        if (not VIDEO.fullmatch(v["id"]) or v["id"] in ids or v.get("channel") != channel
                or v.get("language") != language or v.get("format") != "shorts"
                or v.get("visibility") != "public" or type(v.get("seconds")) is not int
                or not 15 <= v["seconds"] <= 60):
            raise ValueError("duplicate, non-public, unverified, or unmatched Short")
        ids.add(v["id"])
        bounds(v["published_at"])
        arm = v["arm"]
        if arm == "baseline":
            baseline.append(v)
        elif arm in ARMS:
            trials.append(v)
        else:
            raise ValueError("unknown hook style")

    scores = {a: [1, 1] for a in ARMS}
    history = []
    for v in sorted(trials, key=lambda x: (bounds(x["published_at"])[0], x["id"])):
        vs = verify_row(v, observations, as_of)
        matched = [verify_row(b, observations, as_of) for b in baseline
                   if 0 < (bounds(v["published_at"])[0] - bounds(b["published_at"])[0]).days <= 45
                   and abs(b["seconds"] - v["seconds"]) <= 10]
        matched = [m for m in matched if m is not None and m[1] >= MIN_ENGAGED]
        status = "waiting_for_finalized_data"
        if vs is not None and len(matched) < MIN_BASELINES:
            status = "insufficient_matched_baselines"
        elif vs is not None and vs[1] < MIN_ENGAGED:
            status = "insufficient_engaged_views"
        elif vs is not None:
            _, engaged, watched, reaction = vs
            med_engaged = median(m[1] for m in matched)
            med_watch = median(m[2] for m in matched)
            med_reaction = median(m[3] for m in matched)
            if med_watch <= 0 or watched <= 0:
                status = "insufficient_watch_data"
            elif engaged >= 1.20 * med_engaged and watched >= 0.95 * med_watch and reaction >= 0.8 * med_reaction:
                status = "promising"
                scores[v["arm"]][0] += 1
            elif engaged <= 0.80 * med_engaged or watched <= 0.85 * med_watch:
                status = "underperformed"
                scores[v["arm"]][1] += 1
            else:
                status = "inconclusive"
        history.append({"id":v["id"], "arm":v["arm"], "status":status, "matched_baselines":len(matched)})
    pick = None
    reason = "start_one_unique_pilot"
    if not history:
        pick = ARMS[0]
    elif any(h["status"] == "waiting_for_finalized_data" for h in history):
        reason = "wait_do_not_post_another_experiment"
    elif history[-1]["status"].startswith("insufficient") or history[-1]["status"] == "inconclusive":
        reason = "not_enough_evidence_no_style_change"
    else:
        latest = history[-1]
        wins = Counter(h["arm"] for h in history if h["status"] == "promising")
        if latest["status"] == "promising" and wins[latest["arm"]] == 1:
            pick, reason = latest["arm"], "replicate_once_new_story"
        else:
            choices = [a for a in ARMS if a != latest["arm"] or latest["status"] != "underperformed"]
            rnd = random.Random(seed + len(history))
            pick = max(choices, key=lambda a: rnd.betavariate(*scores[a]))
            reason = "try_a_different_strategy" if latest["status"] == "underperformed" else "balance_repeat_and_explore"
    return {"history":history, "style_evidence":scores, "next_arm":pick,
            "reason":reason, "auto_publish":False, "causal_claim":False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("registry")
    p.add_argument("observations")
    p.add_argument("--as-of", type=date.fromisoformat)
    a = p.parse_args()
    with open(a.registry, encoding="utf-8") as h:
        registry = json.load(h)
    with open(a.observations, encoding="utf-8") as h:
        rows = json.load(h)
    print(json.dumps(evaluate(registry, rows, a.as_of or datetime.now(PT).date()), indent=2))


if __name__ == "__main__":
    main()
