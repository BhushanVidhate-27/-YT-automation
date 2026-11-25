"""Long-form explainer title bank and sentence-aligned storyboard helpers."""
import json
import re
from pathlib import Path

TITLE_BANK=Path(__file__).with_name("explainer_titles.json")
def normalized(s):
    return " ".join(re.findall(r"\w+",s.casefold()))

def select_title(titles,used):
    seen={normalized(t) for t in used}
    return next((t for t in titles if normalized(t) not in seen),None)

def sentence_beats(text):
    # One illustration per sentence; split unusually long sentences only at clauses.
    result=[]
    for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9“\"'])",text.strip()):
        if not sentence.strip(): continue
        if len(sentence.split())>28:
            clauses=re.split(r"(?<=[,;:])\s+",sentence)
            current=[]
            for clause in clauses:
                if current and len(" ".join(current+[clause]).split())>24:
                    result.append(" ".join(current));current=[]
                current.append(clause)
            if current:result.append(" ".join(current))
        else:result.append(sentence.strip())
    if not result: raise ValueError("Empty explainer narration")
    return result

def main():
    from drive_handoff import drive_client,list_children,download_json
    import os
    service=drive_client()
    used=[]
    for folder in list_children(service,os.environ["GOOGLE_DRIVE_FOLDER_ID"]):
        if not folder.get("name","").startswith("episode_"):continue
        for item in list_children(service,folder["id"],"READY.json"):
            manifest=download_json(service,item["id"])
            topic=manifest.get("source",{}).get("research",{}).get("topic")
            if topic:used.append(topic)
    titles=json.loads(TITLE_BANK.read_text())
    title=select_title(titles,used)
    if not title:raise RuntimeError("Explainer title bank exhausted")
    result={"source":{"type":"original_editorial_title_bank","inspiration":"question-led educational explainers, no copied narration"},
            "research":{"topic":title,"original_angle":"Answer the question using concrete causal examples, uncertainty and credible source candidates."},
            "editorial_status":"UNVERIFIED"}
    out=Path("output");out.mkdir(exist_ok=True)
    (out/"discovery.json").write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print("Selected original explainer title:",title,flush=True)

if __name__=="__main__":main()
