"""Daily free-quota draft wave. No publication, no paid fallback."""
import datetime as dt
import importlib.util
import hashlib
import time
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
    extra=os.getenv("CF_ACCOUNT_EXTRA","").lower()
    ids=[a.lower(),b.lower()]+([extra] if extra else [])
    if any(not re.fullmatch(r"[0-9a-f]{32}",v) for v in ids) or len(set(ids))!=len(ids):
        raise RuntimeError("Invalid or shared Cloudflare account: parallel spending blocked")
    if not x or not y or x==y:raise RuntimeError("Missing or shared Drive root: parallel planning blocked")
    print("Two distinct Cloudflare account IDs and Drive roots verified",flush=True)

def provider_error(exc):
    message=str(exc).lower()
    if "cloudflare" in message and re.search(r"\b3036\b|daily free allocation|daily neuron (?:limit|quota)",message):
        return "exhausted"
    if "cloudflare" in message and re.search(r"http 429\b|\b3040\b",message):
        return "temporary"
    return "other"

def optional_usage(quota,account,token):
    try:
        return quota.usage(account,token)
    except (ValueError,OSError,TimeoutError,KeyError,TypeError):
        print("Cloudflare analytics unavailable; balance unknown; using owner-confirmed free tier and bounded requests",flush=True)
        return None

def remaining_calls(record):
    """Conservative per-account ceiling, even when analytics is unavailable."""
    used=max(record.get("measured_used",0),
             record.get("baseline",0)+record["attempted_neurons"])
    return max(0,LIMIT-RESERVE-used)//PER_CALL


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
    if os.getenv("CF_OWNER_CONFIRMED_FREE_ONLY")!="true":
        raise RuntimeError("Free-tier account confirmation required")
    primary=(os.environ["CLOUDFLARE_ACCOUNT_ID"],os.environ["CLOUDFLARE_API_TOKEN"],os.getenv("CF_ANALYTICS_TOKEN"))
    extra=(os.getenv("CF_EXTRA_ACCOUNT_ID"),os.getenv("CF_EXTRA_API_TOKEN"),os.getenv("CF_EXTRA_ANALYTICS_TOKEN"))
    pool=[primary]
    if code=="hs" and extra[0] and extra[1] and extra[0].lower()!=primary[0].lower():
        pool.append(extra)
    ledger_dir=create_folder(service,root,"Daily quota ledger")
    name=marker["utc_day"]+"-v2.json"
    entries=list_children(service,ledger_dir,name)
    if len(entries)>1:raise RuntimeError("Duplicate quota ledger")
    local=Path(name)
    if entries:
        ledger_id=entries[0]["id"]
        ledger=download_json(service,ledger_id)
    else:
        ledger={"utc_day":marker["utc_day"],"accounts":{},"slots":{}}
        local.write_text(json.dumps(ledger))
        ledger_id=upload_file(service,ledger_dir,local)["drive_id"]
    if ledger.get("utc_day")!=marker["utc_day"] or not isinstance(ledger.get("accounts"),dict) or not isinstance(ledger.get("slots"),dict):
        raise RuntimeError("Invalid persistent quota ledger")
    def persist():
        update_manifest(service,ledger_id,ledger)
        if download_json(service,ledger_id)!=ledger:raise RuntimeError("Quota ledger write not verified")
    def account_key(account):
        return hashlib.sha256(account.lower().encode()).hexdigest()
    for account,token,analytics in pool:
        record=ledger["accounts"].setdefault(account_key(account),{"attempted_neurons":0,"exhausted":False})
        if type(record.get("attempted_neurons")) is not int or record["attempted_neurons"]<0 or type(record.get("exhausted")) is not bool:
            raise RuntimeError("Invalid account ledger")
        if not record["exhausted"]:
            measured=optional_usage(quota,account,analytics or token)
            if measured is not None:
                print("Verified account remaining neurons:",max(0,LIMIT-measured),flush=True)
                record["measured_used"]=max(record.get("measured_used",0),measured)
                record["baseline"]=max(record.get("baseline",0),measured-record["attempted_neurons"])
                if measured>=LIMIT:record["exhausted"]=True
    persist()
    if all(ledger["accounts"][account_key(a)]["exhausted"] for a,_,_ in pool):
        print("NO_DRAFT: all assigned accounts exhausted",flush=True)
        return
    if sum(remaining_calls(ledger["accounts"][account_key(a)]) for a,_,_ in pool if not ledger["accounts"][account_key(a)]["exhausted"])<MIN_CALLS:
        print("NO_DRAFT: conservative daily budget cannot support a complete draft",flush=True)
        return
    key=marker["slot"]
    if key in ledger["slots"]:
        print("NO_DRAFT: wave already claimed; no duplicate spend",flush=True)
        return
    ledger["slots"][key]={"run_id":os.environ["GITHUB_RUN_ID"],"state":"claimed","calls":0}
    persist()
    def allowance():
        return MAX_CALLS
    def guard(limit):
        import reference_video as rv
        original=rv.cloudflare_reference_image
        def bounded(prompt,refs,orientation):
            record=ledger["slots"][key]
            if orientation!="portrait" or len(refs)>4:
                raise RuntimeError("Unsafe image request shape")
            for account,token,_ in pool:
                state=ledger["accounts"][account_key(account)]
                if state["exhausted"] or remaining_calls(state)==0:continue
                for attempt in range(2):
                    base.before_cutoff(240)
                    if record["calls"]>=limit:
                        raise RuntimeError("Per-episode image request cap reached")
                    if remaining_calls(state)==0:break
                    record["calls"]+=1
                    state["attempted_neurons"]+=PER_CALL
                    persist()
                    base.before_cutoff(240)
                    os.environ["CLOUDFLARE_ACCOUNT_ID"]=account
                    os.environ["CLOUDFLARE_API_TOKEN"]=token
                    try:
                        return original(prompt,refs,orientation)
                    except Exception as exc:
                        kind=provider_error(exc)
                        if kind=="exhausted":
                            state["exhausted"]=True
                            persist()
                            print("Provider confirmed daily free quota exhausted; trying next assigned account",flush=True)
                            break
                        if kind=="temporary":
                            if attempt==0:
                                base.before_cutoff(270)
                                time.sleep(20)
                                continue
                            print("Temporary capacity limit; trying another account if available",flush=True)
                            break
                        raise
            if all(ledger["accounts"][account_key(a)]["exhausted"] for a,_,_ in pool):
                raise RuntimeError("All assigned Cloudflare accounts exhausted")
            raise RuntimeError("Cloudflare temporarily unavailable; retry in a later wave")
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
