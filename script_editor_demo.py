"""Render a local before/after report from hand-authored script examples."""
import json
from pathlib import Path
from script_editor_preview import editor_packet, finalize, required_checks

EXAMPLE = Path(__file__).resolve().parent / "feedback" / "script-preview" / "roman-tree.json"


def demo(data):
    brief = data["brief"]
    reports = {}
    for name, row in data["variants"].items():
        draft = row["draft"]
        packet = editor_packet(brief, draft)
        failed = set(row["editorial_judgment"]["failed"])
        review = {"schema_version":1, "source":"fixture",
                  "brief_digest":packet["brief_digest"], "draft_digest":packet["draft_digest"],
                  "verdict":"revise" if failed else "approve",
                  "scene_ids":[s["id"] for s in draft["scenes"]],
                  "checks":{check:check not in failed for check in required_checks(brief)},
                  "notes":row["editorial_judgment"]["notes"]}
        reports[name] = {**finalize(brief,draft,review),
                         "first_line": {lang:draft["scenes"][0][f"narration_{lang}"] for lang in ("en","hi")},
                         "last_line": {lang:draft["scenes"][-1][f"narration_{lang}"] for lang in ("en","hi")}}
    return {"evidence":"hand-authored editorial fixtures, not a model or audience performance experiment",
            "variants": reports, "media_generated":False, "publish_allowed":False}


if __name__ == "__main__":
    report = demo(json.loads(EXAMPLE.read_text(encoding="utf-8")))
    cato = json.loads(EXAMPLE.with_name("cato-sacred-grove.json").read_text(encoding="utf-8"))
    report["grounded_dramatization"] = {"review": demo(cato), "brief": cato["brief"],
                                         "draft": cato["variants"]["after"]["draft"]}
    print(json.dumps(report, ensure_ascii=False, indent=2))
