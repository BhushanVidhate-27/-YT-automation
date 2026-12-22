"""Offline, deterministic Shorts feedback review. No provider or publishing access."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import sys

SCHEMA = 1
RULES = {
    "premise_match": "Using the agreed premise rather than replacing it with an unrelated topic.",
    "actor_action_hook": "Opening on an expressive protagonist doing one immediately readable action.",
    "visible_stakes": "Showing what the actor risks or wants before giving background.",
    "physical_comedy": "Telling the joke through timed character action and reaction, not narration alone.",
    "title_card_open": "Using an empty establishing shot or title card as the first beat.",
    "diagram_led": "Using diagrams in place of character action.",
}
LANGS = {"en", "hi", "any"}
GUARDS = ("original_assets", "original_script", "no_false_claims")
RATINGS = ("reference_fit", "visual_story", "clarity")
ID_RE = re.compile(r"[a-z0-9][a-z0-9_.-]{0,79}\Z")
RATING_SCALE = range(1, 6)


def object_(x, label):
    if not isinstance(x, dict):
        raise ValueError(f"{label} must be a JSON object")
    return x


def list_(x, label):
    if not isinstance(x, list):
        raise ValueError(f"{label} must be a JSON list")
    return x


def identifier(x, label):
    if not isinstance(x, str) or not ID_RE.fullmatch(x):
        raise ValueError(f"{label} is not a valid ID")
    return x


def text_(x, label, limit=300):
    if not isinstance(x, str) or not x.strip() or len(x) > limit:
        raise ValueError(f"{label} must be 1–{limit} characters")
    return x.strip()


def feedback(row):
    row = object_(row, "feedback record")
    if set(row) != {"id", "language", "reference", "verdict", "signals", "reason", "source"}:
        raise ValueError("feedback must have exactly id, language, reference, verdict, signals, reason, source")
    identifier(row["id"], "feedback ID")
    if row["language"] not in LANGS or row["verdict"] not in {"approved", "rejected"}:
        raise ValueError("invalid feedback language or verdict")
    if row["source"] not in {"owner", "owner_decision_reviewer_interpretation", "fixture"}:
        raise ValueError("invalid feedback source")
    identifier(row["reference"], "reference key")
    text_(row["reason"], "feedback reason")
    signals = list_(row["signals"], "signals")
    if not signals:
        raise ValueError("feedback needs at least one structured signal")
    seen = set()
    for signal in signals:
        signal = object_(signal, "signal")
        if set(signal) != {"feature", "judgment"} or signal["feature"] not in RULES or signal["judgment"] not in {"prefer", "avoid"}:
            raise ValueError("invalid feedback feature or judgment")
        if signal["feature"] in seen:
            raise ValueError("duplicate feature in feedback record")
        seen.add(signal["feature"])
    return row


def items(data, key):
    data = object_(data, key)
    if type(data.get("schema_version")) is not int or data["schema_version"] != SCHEMA:
        raise ValueError(f"unsupported schema version for {key}")
    found = {}
    for item in list_(data.get(key), key):
        item = object_(item, key)
        key_ = identifier(item.get("id"), f"{key} ID")
        if key_ in found:
            raise ValueError(f"duplicate {key} ID: {key_}")
        found[key_] = item
    return found


def record(ledger, row):
    existing = items(ledger, "feedback")
    for item in existing.values():
        feedback(item)
    feedback(row)
    if row["id"] in existing:
        raise ValueError("feedback ID already exists; use a new ID")
    return {"schema_version": SCHEMA, "feedback": [*existing.values(), row]}


def recommend(ledger, candidate_data, *, language, reference, include_fixtures=False):
    if language not in {"en", "hi"}:
        raise ValueError("recommendation language must be en or hi")
    identifier(reference, "reference key")
    weights = defaultdict(int)
    evidence = defaultdict(list)
    for row in items(ledger, "feedback").values():
        feedback(row)
        if row["source"] == "fixture" and not include_fixtures:
            continue
        if row["language"] not in {language, "any"} or row["reference"] not in {reference, "all"}:
            continue
        weight = 2 if row["reference"] == reference else 1
        for signal in row["signals"]:
            feature = signal["feature"]
            weights[feature] += weight if signal["judgment"] == "prefer" else -weight
            evidence[feature].append(row["id"])
    ranked = []
    for id_, row in items(candidate_data, "candidates").items():
        title = text_(row.get("title"), "candidate title", 120)
        brief = text_(row.get("brief"), "candidate brief", 700)
        features = list_(row.get("features"), "candidate features")
        if any(not isinstance(f, str) or f not in RULES for f in features) or len(features) != len(set(features)):
            raise ValueError("invalid or duplicate candidate feature")
        guards = object_(row.get("guards"), "candidate guards")
        if set(guards) != set(GUARDS) or any(type(v) is not bool for v in guards.values()):
            raise ValueError("all candidate guard flags must be explicit booleans")
        failures = [g for g in GUARDS if not guards[g]]
        adjustments = {f: weights[f] for f in sorted(features) if weights[f]}
        ranked.append({"id": id_, "title": title, "brief": brief, "eligible": not failures,
                       "guard_failures": failures, "score": sum(adjustments.values()),
                       "feedback_adjustments": adjustments})
    ranked.sort(key=lambda r: (not r["eligible"], -r["score"], r["id"]))
    eligible = next((x for x in ranked if x["eligible"]), None)
    guidance = [{"feature": f, "preference": "prefer" if n > 0 else "avoid", "weight": abs(n),
                 "guidance": RULES[f], "feedback_ids": sorted(set(evidence[f]))}
                for f, n in sorted(weights.items(), key=lambda kv: (-abs(kv[1]), kv[0])) if n]
    return {"schema_version": SCHEMA, "status": "suggestion_only", "language": language,
            "reference": reference, "suggested_brief": eligible, "ranking": ranked,
            "guidance": guidance, "includes_fixtures": include_fixtures, "applied": False}


def evaluate(baseline, candidate, *, approval=None):
    old = items(baseline, "cases")
    new = items(candidate, "cases")
    if not old or set(old) != set(new):
        raise ValueError("baseline and candidate need the same nonempty set of case IDs")
    deltas, all_guard_failures, fixture_flags = [], [], set()
    for id_ in sorted(old):
        def checked(row):
            if row.get("source") not in {"human_offline_review", "fixture"}:
                raise ValueError("evaluation accepts human offline reviews or fixtures, not analytics")
            fixture_flags.add(row["source"])
            scores = object_(row.get("ratings"), "ratings")
            guards = object_(row.get("guards"), "guards")
            if set(scores) != set(RATINGS) or any(type(s) is not int or s not in RATING_SCALE for s in scores.values()):
                raise ValueError("evaluation ratings must be three integer 1–5 scores")
            if set(guards) != set(GUARDS) or any(type(v) is not bool for v in guards.values()):
                raise ValueError("evaluation guards must be explicit booleans")
            return scores, guards
        prior, _ = checked(old[id_])
        following, guards = checked(new[id_])
        change = {metric: following[metric] - prior[metric] for metric in RATINGS}
        failed = [guard for guard in GUARDS if not guards[guard]]
        all_guard_failures.extend(f"{id_}:{rule}" for rule in failed)
        deltas.append({"id": id_, "rating_delta": change, "guard_failures": failed})
    gain = sum(sum(row["rating_delta"].values()) for row in deltas)
    no_regression = all(delta >= 0 for row in deltas for delta in row["rating_delta"].values())
    passes = gain > 0 and no_regression and not all_guard_failures and len(deltas) >= 3
    genuine = fixture_flags == {"human_offline_review"}
    approval_id = None
    if approval is not None:
        approval = object_(approval, "approval")
        if set(approval) != {"id", "decision"} or approval["decision"] not in {"approved", "rejected"}:
            raise ValueError("approval needs an id and an approved/rejected decision")
        approval_id = identifier(approval["id"], "human approval ID")
    status = "revise"
    if passes:
        if not genuine:
            status = "fixture_only"
        elif approval is None:
            status = "needs_human_approval"
        elif approval["decision"] == "approved":
            status = "approved_for_manual_consideration"
        else:
            status = "human_rejected"
    return {"schema_version": SCHEMA, "status": status, "basis": "human_offline_ratings_not_youtube_metrics",
            "total_rating_delta": gain, "cases": deltas, "guard_failures": all_guard_failures,
            "no_rating_regressions": no_regression, "minimum_cases": 3,
            "approval_id": approval_id, "applied": False}


def main(argv=None, stdin=None, stdout=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("record", "recommend", "evaluate"))
    parser.add_argument("input", nargs="?", default="-", help="JSON envelope path, or - for stdin")
    parser.add_argument("--ledger", type=Path, help="read the versioned feedback ledger from this path (record/recommend)")
    args = parser.parse_args(argv)
    try:
        stream = stdin if stdin is not None else sys.stdin
        raw = stream.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
        data = object_(json.loads(raw), "input envelope")
        if args.ledger is not None:
            if args.command == "evaluate" or "ledger" in data:
                raise ValueError("pass --ledger only for record/recommend without an embedded ledger")
            data["ledger"] = json.loads(args.ledger.read_text(encoding="utf-8"))
        if args.command == "record":
            result = record(data["ledger"], data["feedback"])
        elif args.command == "recommend":
            fixture_flag = data.get("include_fixtures", False)
            if type(fixture_flag) is not bool:
                raise ValueError("include_fixtures must be a boolean")
            result = recommend(data["ledger"], data["candidates"], language=data["language"], reference=data["reference"], include_fixtures=fixture_flag)
        else:
            result = evaluate(data["baseline"], data["candidate"], approval=data.get("approval"))
        json.dump(result, stdout if stdout is not None else sys.stdout, ensure_ascii=False, indent=2)
        print(file=stdout if stdout is not None else sys.stdout)
    except (ValueError, KeyError, TypeError, OSError) as exc:
        parser.exit(2, f"shorts feedback: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
