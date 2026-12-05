import hashlib
import json
import sys
from pathlib import Path

ROWS = Path("original_history_topics.json")
# Avoid recent topics or adjacent retreads (time, heat, water, navigation, relationships).
EXCLUDED = {"human-history-01","human-history-05","human-history-06","human-history-07","human-history-10"}
EXCLUDED_TERMS = ("clock","time at night","water","cool","heat","partner","marriage","navigat","harappa","milestone","bath"," aqueduct","winter")
def make_plan():
    rows = json.loads(ROWS.read_text(encoding="utf-8"))
    rows = [r for r in rows if r["id"] not in EXCLUDED and not any(term in r["topic"].casefold() for term in EXCLUDED_TERMS)]
    rows.sort(key=lambda r: (r["lane"] != "broad-curiosity", hashlib.sha256(("dec05-long-batch:" + r["id"]).encode()).hexdigest()))
    selected = rows[:12]
    if not selected or len({r["topic"].casefold() for r in selected}) != len(selected):
        raise ValueError("Empty or duplicate title plan")
    return selected
if __name__ == "__main__":
    selected = make_plan()
    Path("nightly-long-plan.json").write_text(json.dumps(selected, indent=2, ensure_ascii=False)+"\n",encoding="utf-8")
    for i,row in enumerate(selected,1):
        print(f'TITLE {i:02d} | {row["topic"]}',flush=True)
