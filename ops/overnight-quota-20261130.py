"""Read-only Cloudflare usage check; never calls inference or logs credentials."""
import datetime as dt
import json
import math
import os
import re
import urllib.request
UTC=dt.timezone.utc
DAY="2026-11-30"
RESET=dt.datetime(2026,12,1,tzinfo=UTC)
LIMIT=10000
PER_CALL=130 # ceil(4 output tiles * 26.05 + up to 4 input tiles * 5.37)
EPISODE=18*PER_CALL
RESERVE=500
QUERY="""query { viewer { accounts(filter: {accountTag: "%s"}) {
 aiInferenceAdaptiveGroups(limit: 10, filter: {date_geq: "%s", date_leq: "%s"}) {
 count sum { totalNeurons } dimensions { date }
 } } } }"""
def usage(account, token):
    if not re.fullmatch(r"[0-9a-fA-F]{32}",account) or not token:
        raise ValueError("credential missing or invalid")
    req=urllib.request.Request("https://api.cloudflare.com/client/v4/graphql",
        data=json.dumps({"query":QUERY%(account,DAY,DAY)}).encode(),
        headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=30) as response:
        result=json.load(response)
    if result.get("errors"):
        raise ValueError("analytics query rejected; Account Analytics Read may be needed")
    accounts=result["data"]["viewer"]["accounts"]
    if len(accounts)!=1:raise ValueError("account analytics unavailable")
    rows=accounts[0]["aiInferenceAdaptiveGroups"]
    if not isinstance(rows,list) or not rows or len(rows)>=10:
        raise ValueError("no usable complete daily usage record")
    total=0
    for row in rows:
        if row["dimensions"]["date"]!=DAY:raise ValueError("wrong UTC day")
        value=row["sum"]["totalNeurons"]
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or value<0:
            raise ValueError("invalid neuron count")
        total+=value
    return math.ceil(total)
def main():
    seen={}
    for lang in ("EN","HI"):
        account=os.environ.get("CF_ACCOUNT_"+lang,"")
        token=os.environ.get("CF_TOKEN_"+lang,"")
        if account and account in seen:
            print(lang+": shared account with "+seen[account]+"; do not double-count",flush=True)
            continue
        if account:seen[account]=lang
        try:
            if dt.datetime.now(UTC)>=RESET:raise ValueError("old UTC-day window ended")
            used=usage(account,token)
            remaining=max(0,LIMIT-used)
            safe=max(0,remaining-RESERVE)
            print(json.dumps({"language":lang,"utc_day":DAY,"used_neurons":used,"remaining_neurons":remaining,"estimated_max_shorts_at_18_calls":safe//EPISODE,"reserve":RESERVE}),flush=True)
        except Exception as exc:
            print(lang+": QUOTA_UNVERIFIED ("+type(exc).__name__+"); no inference authorized",flush=True)
if __name__=="__main__":main()
