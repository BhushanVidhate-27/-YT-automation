"""Local provider contracts and audit helpers; no provider calls in tests."""
import base64, hashlib, io, json, math, os
from datetime import datetime, timezone
from pathlib import Path
from PIL import Image, ImageStat

class PromptBlocked(RuntimeError):
    """Provider safety refusal; do not retry or route to another generator."""
class ReviewPending(RuntimeError):
    """Uncertain/invalid review is not a reason to generate another image."""
class RequestBudgetReached(RuntimeError):
    pass

def safety_refused(response):
    try:
        rows=response.json().get("errors",[])
    except (ValueError,AttributeError,TypeError):return False
    if not isinstance(rows,list):return False
    return any(isinstance(x,dict) and (str(x.get("code"))=="8007" or "nsfw" in str(x.get("message","")).lower() or "safety" in str(x.get("message","")).lower()) for x in rows)

def schnell_payload(prompt,steps):
    if not isinstance(prompt,str) or not 1<=len(prompt)<=2048 or not prompt.strip():
        raise ValueError("FLUX.1 prompt outside documented limits")
    if type(steps) is not int or not 1<=steps<=8:raise ValueError("FLUX.1 steps outside documented limits")
    return {"prompt":prompt,"steps":steps}

def decode_image(response,min_edge=512):
    if response.headers.get("content-type","").lower().startswith("image/"):
        raw=response.content
    else:
        obj=response.json()
        if not isinstance(obj,dict) or obj.get("success") is False:
            raise ValueError("Image endpoint returned unsuccessful response")
        result=obj.get("result")
        value=(result.get("image") if isinstance(result,dict) else None) or obj.get("image")
        if not isinstance(value,str) or not value:raise ValueError("Missing image output")
        raw=base64.b64decode(value,validate=True)
    with Image.open(io.BytesIO(raw)) as im:
        if im.format not in ("JPEG","PNG","WEBP") or min(im.size)<min_edge:
            raise ValueError("Invalid image format or minimum resolution")
        im.verify()
    with Image.open(io.BytesIO(raw)) as im:
        im.load()
        if max(ImageStat.Stat(im.convert("RGB")).stddev)<7:raise ValueError("Blank generated image")
        return raw,im.size

def estimated_schnell_neurons(size,steps):
    return round(math.ceil(size[0]/512)*math.ceil(size[1]/512)*4.8+steps*9.6,2)

def reserve_request(root,scene,payload):
    path=Path(root)/"image_request_audit.json"
    rows=json.loads(path.read_text()) if path.exists() else []
    day=datetime.now(timezone.utc).date().isoformat()
    today=[x for x in rows if x["day"]==day]
    cap=int(os.getenv("MAX_IMAGE_REQUESTS","180"))
    if len(today)>=cap:raise RequestBudgetReached("Configured daily episode image request budget reached")
    est=estimated_schnell_neurons((1024,1024),payload["steps"])
    # An episode-local estimate, NOT the account's actual remaining balance.
    if sum(x.get("estimated_neurons",0) for x in today)+est>9000:
        raise RequestBudgetReached("Estimated daily episode neuron budget reached")
    row={"day":day,"scene":scene,"prompt_sha256":hashlib.sha256(payload["prompt"].encode()).hexdigest(),"steps":payload["steps"],"estimated_neurons":est,"outcome":"started"}
    rows.append(row)
    path.write_text(json.dumps(rows))
    return path,rows,row

def record_result(ticket,outcome,size=None):
    path,rows,row=ticket
    row["outcome"]=outcome
    if size:
        row["dimensions"]=list(size)
        row["estimated_neurons"]=estimated_schnell_neurons(size,row["steps"])
    path.write_text(json.dumps(rows))
    print("Image API audit:",json.dumps(row),flush=True)

CATEGORIES=["missing_action","historical_error","readable_text","watermark","severe_artifact","safety"]
QA_SCHEMA={"type":"object","properties":{
    "decision":{"type":"string","enum":["pass","reject","uncertain"]},
    "defects":{"type":"array","items":{"type":"object","properties":{
        "category":{"type":"string","enum":CATEGORIES},
        "observation":{"type":"string"},"correction":{"type":"string"}},
        "required":["category","observation","correction"]}}},
    "required":["decision","defects"]}

def validate_review(value):
    if not isinstance(value,dict) or value.get("decision") not in ("pass","reject","uncertain") or not isinstance(value.get("defects"),list):
        raise ReviewPending("Invalid review schema; keep image for review")
    decision=value["decision"]
    defects=value["defects"]
    for item in defects:
        if not isinstance(item,dict) or item.get("category") not in CATEGORIES or not all(isinstance(item.get(k),str) and item[k].strip() for k in ("observation","correction")):
            raise ReviewPending("Invalid visual evidence; keep image for review")
    if (decision=="pass" and defects) or (decision=="reject" and not defects):
        raise ReviewPending("Inconsistent review; keep image for review")
    return decision,defects

def review_contract(ask,meaning,path):
    from visual_prompting import REVIEW_RULES
    # Drop old free-form output instruction, replacing it with a real schema.
    rules=REVIEW_RULES.split("Return JSON")[0]+" Return decision pass/reject/uncertain and defects. Use reject only for a concrete material defect. For readable text or watermark state its visible location and actual readable characters or visible mark. For missing action explain what is visibly depicted instead. If ambiguous use uncertain; do not guess. Do not recommend altering or bypassing safety filters."
    first=ask(rules,meaning,[path],schema=QA_SCHEMA)
    decision,defects=validate_review(first)
    if decision=="pass":return {"pass":True,"issues":[],"contract":first}
    if any(x["category"]=="safety" for x in defects):
        raise ReviewPending("Potential unsafe image; manual inspection required")
    second=ask(rules+" Independently assess the image without assuming any previous decision.",meaning,[path],schema=QA_SCHEMA)
    other,other_defects=validate_review(second)
    if any(x["category"]=="safety" for x in other_defects):
        raise ReviewPending("Potential unsafe image; manual inspection required")
    if decision=="reject" and other=="reject":
        confirmed={x["category"] for x in defects}&{x["category"] for x in other_defects}
        if confirmed:
            return {"pass":False,"issues":[x["observation"]+" Correction: "+x["correction"] for x in other_defects if x["category"] in confirmed],"first_review":first,"contract":second}
    if decision=="uncertain" and other=="pass":
        return {"pass":True,"issues":[],"first_review":first,"contract":second}
    error=ReviewPending("Reviewers disagree or evidence is uncertain; preserve image without regeneration")
    error.reviews=(first,second)
    raise error
