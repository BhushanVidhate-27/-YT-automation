"""Reuse existing illustrations for a bounded delivery-only recovery."""
import hashlib, json, os, shutil
from pathlib import Path

def enabled():
    return os.getenv("VIDEO1_ASSET_ONLY") == "true" and os.getenv("RESUME_RUN_ID") == "46165198531"

def choose_existing(root, plan, index):
    from manual_pipeline import model, digest, review_long_image
    from adjusted_image_review import CHECKS, SCHEMA, valid, budget, used
    from production_standards import validate_source_image
    root=Path(root)
    audit=root/"manual_image_review.json"
    rows=json.loads(audit.read_text()) if audit.exists() else {}
    entry=plan[index]
    meaning="Subject: "+str(entry.get("subject",""))+"\nRequired action: "+str(entry.get("single_action",""))+"\nNarration: "+str(entry.get("narration",""))
    if used(rows,index)>=budget(len(plan)):
        return None
    dest=root/"scenes"/("image_%03d.jpg"%index)
    # Existing neighboring approved artwork is a candidate, never assumed relevant.
    candidates=[]
    for j in sorted(range(len(plan)),key=lambda j:abs(j-index)):
        if j==index:continue
        row=rows.get(str(j),{})
        p=root/"scenes"/("image_%03d.jpg"%j)
        if row.get("passed") is True and not row.get("adjusted") and p.is_file() and row.get("sha256")==digest(p):
            candidates.append((j,p))
        if len(candidates)>=8:break
    # Try the original image first if present; independently assess both visual quality and context.
    if dest.is_file():candidates.insert(0,(index,dest))
    for j,p in candidates:
        try:validate_source_image(p)
        except (ValueError,OSError,RuntimeError):continue
        rules=("Review this existing illustration for the exact target scene. It may be reused only if safe, "
               "contextually appropriate, depicts the required subject/action, historically plausible, "
               "usable, and free of watermarks, readable text artifacts and severe defects. "
               "Minor composition/style differences or reuse are the only allowed compromise. "
               "Answer every boolean, false if uncertain. Describe the visible evidence. "
               "Do not reinterpret or bypass any provider refusal.")
        verdict=model(rules,meaning,[p],schema=SCHEMA)
        if not valid(verdict):continue
        # A second review for any substituted image or previously rejected asset.
        other=model(rules+" Independently verify the exact illustration.",meaning,[p],schema=SCHEMA)
        if not valid(other):continue
        if p!=dest:shutil.copyfile(p,dest)
        prompt=str(entry.get("image_prompt",""))+"\nRequired action: "+str(entry.get("single_action",""))+"\nNarration: "+str(entry.get("narration",""))
        rows[str(index)]={"sha256":digest(dest),"context":hashlib.sha256(prompt.encode()).hexdigest(),
                         "passed":True,"adjusted":True,"issues":[],
                         "adjustment":{"checks":[verdict,other],"source_scene":j,"asset_only":True},
                         "attempt_history":rows.get(str(index),{}).get("attempt_history",[])}
        audit.write_text(json.dumps(rows,ensure_ascii=False,indent=2))
        # Mark reuse honestly; never claim this is a newly generated image.
        dest.with_suffix(".source.json").write_text(json.dumps({"kind":"reused_verified_illustration","source_scene":j}))
        print("ASSET_ONLY approved existing scene",j,"for",index,flush=True)
        return dest
    return None
