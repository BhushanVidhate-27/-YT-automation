"""Daily free-quota draft wave. No publication, no paid fallback."""
import datetime as dt
import importlib.util
import json
import math
import os
import re
import sys
from pathlib import Path

UTC=dt.timezone.utc
PER_CALL=130
MIN_CALLS=9
MAX_CALLS=18
RESERVE=500
LIMIT=10000

def load(name,filename):
    spec=importlib.util.spec_from_file_location(name,Path(__file__).with_name(filename))
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def clock():
    return dt.datetime.now(UTC)

def window(marker,now):
    slot=dt.datetime.strptime(marker["slot"],"%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    if slot.minute!=30 or slot.second!=0 or not 13<=slot.hour<=22:
        raise RuntimeError("Slot must be an hourly 19:00-04:00 IST wave")
    if slot.date().isoformat()!=marker["utc_day"]:
        raise RuntimeError("Slot UTC day mismatch")
    cutoff=dt.datetime.combine(slot.date()+dt.timedelta(days=1),dt.time(),UTC)-dt.timedelta(minutes=30)
    if now<slot or now>=slot+dt.timedelta(minutes=45) or now+dt.timedelta(minutes=40)>cutoff:
        raise RuntimeError("Stale wave or insufficient time before 05:00 IST")
    return slot,cutoff

def plan(used,now,cutoff):
    remaining=max(0,LIMIT-used)
    safe=max(0,remaining-RESERVE)
    calls=min(MAX_CALLS,safe//PER_CALL)
    possible=safe//(MIN_CALLS*PER_CALL)
    conservative=safe//(MAX_CALLS*PER_CALL)
    slots=math.ceil((cutoff-now).total_seconds()/3600)
    return {"remaining":remaining,"calls":calls,"possible":possible,
            "conservative":conservative,"slots":slots,
            "start":calls>=MIN_CALLS and slots<=possible+1}

def verify_distinct():
    a,b=(os.getenv("CF_ACCOUNT_"+s,"") for s in ("EN","HI"))
    x,y=(os.getenv("DRIVE_ROOT_"+s,"") for s in ("EN","HI"))
    if not all(re.fullmatch(r"[0-9a-fA-F]{32}",v) for v in (a,b)):
        raise RuntimeError("Missing Cloudflare account ID")
    if a.lower()==b.lower():raise RuntimeError("Shared Cloudflare account: parallel spending blocked")
    if not x or not y or x==y:raise RuntimeError("Missing or shared Drive root: parallel planning blocked")
    print("Two distinct Cloudflare account IDs and Drive roots verified",flush=True)

def main(code):
    if code not in ("es","hs"):raise RuntimeError("Invalid language")
    marker=json.loads(Path("daily-wave.json").read_text())
    now=clock()
    slot,cutoff=window(marker,now)
    base=load("base_draft","overnight-drafts-20261130.py")
    quota=load("daily_quota","overnight-quota-20261130.py")
    quota.DAY=marker["utc_day"]
    base.CUTOFF=cutoff
    from drive_handoff import drive_client,create_folder,list_children,download_json,upload_file,update_manifest
    service=drive_client()
    root=os.environ["GOOGLE_DRIVE_FOLDER_ID"]
    account=os.environ["CLOUDFLARE_ACCOUNT_ID"]
    token=os.getenv("CF_ANALYTICS_TOKEN") or os.environ["CLOUDFLARE_API_TOKEN"]
    def measured():
        return quota.usage(account,token)
    used=measured() # before any generation
    ledger_dir=create_folder(service,root,"Daily quota ledger")
    name=marker["utc_day"]+".json"
    entries=list_children(service,ledger_dir,name)
    if len(entries)>1:raise RuntimeError("Duplicate quota ledger")
    local=Path(name)
    if entries:
        ledger_id=entries[0]["id"]
        ledger=download_json(service,ledger_id)
    else:
        ledger={"utc_day":marker["utc_day"],"baseline":used,"attempted_neurons":0,"slots":{}}
        local.write_text(json.dumps(ledger))
        ledger_id=upload_file(service,ledger_dir,local)["drive_id"]
    if ledger.get("utc_day")!=marker["utc_day"] or type(ledger.get("baseline")) is not int or type(ledger.get("attempted_neurons")) is not int or min(ledger["baseline"],ledger["attempted_neurons"])<0 or not isinstance(ledger.get("slots"),dict):
        raise RuntimeError("Invalid persistent quota ledger")
    def effective():
        return max(measured(),ledger["baseline"]+ledger["attempted_neurons"])
    def persist():
        update_manifest(service,ledger_id,ledger)
        if download_json(service,ledger_id)!=ledger:raise RuntimeError("Quota ledger write not verified")
    budget=plan(effective(),clock(),cutoff)
    print("DAILY_QUOTA "+json.dumps(budget),flush=True)
    if not budget["start"]:
        print("NO_DRAFT: insufficient verified allowance or not yet in dynamic production window",flush=True)
        return
    key=marker["slot"]
    if key in ledger["slots"]:
        print("NO_DRAFT: wave already claimed; no duplicate spend",flush=True)
        return
    ledger["slots"][key]={"run_id":os.environ["GITHUB_RUN_ID"],"state":"claimed","calls":0}
    persist()
    def allowance():
        return budget["calls"]
    def guard(limit):
        import reference_video as rv
        original=rv.cloudflare_reference_image
        def bounded(prompt,refs,orientation):
            base.before_cutoff(240)
            record=ledger["slots"][key]
            if orientation!="portrait" or len(refs)>4 or record["calls"]>=limit or effective()+PER_CALL+RESERVE>LIMIT:
                raise RuntimeError("Safe quota limit reached; no more image requests")
            # Persist attempted maximum cost before contacting the provider; ambiguous
            # timeouts count as spent rather than being automatically retried.
            record["calls"]+=1
            ledger["attempted_neurons"]+=PER_CALL
            persist()
            base.before_cutoff(240)
            print("Daily bounded image request",record["calls"],"of",limit,flush=True)
            return original(prompt,refs,orientation)
        rv.cloudflare_reference_image=bounded
    base.allowance=allowance
    base.install_guard=guard
    # Separate languages use their own durable per-channel history. Prefer disjoint
    # source partitions, then unused topics from the other approved partition.
    import cartoon_fiction as fiction
    original_select=fiction.select
    def select(reserved,topics):
        first,second=("v1","v2") if code=="es" else ("v2","v1")
        for variant in (first,second):
            if any(p["id"] not in reserved and fiction.normalized(p["topic"]) not in topics for p in fiction.premises(variant)):
                brief,scripts,_=fiction.plan(variant,reserved,topics)
                return brief,scripts
        raise RuntimeError("Approved PDF topics exhausted; no repeated topic")
    fiction.select=select
    try:
        sys.argv=[sys.argv[0],code]
        base.main()
        ledger["slots"][key]["state"]="draft_verified"
    except BaseException:
        ledger["slots"][key]["state"]="held"
        raise
    finally:
        persist()

if __name__=="__main__":
    if sys.argv[1]=="distinct":verify_distinct()
    else:main(sys.argv[1])
