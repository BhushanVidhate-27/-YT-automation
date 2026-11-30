"""Bounded, one-night, draft-only production runner."""
import datetime as dt
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT=Path("short_output")
CUTOFF=dt.datetime(2026,11,30,23,30,tzinfo=dt.timezone.utc)
MAX_CALLS=18
PER_CALL=130
RESERVE=500

def before_cutoff(seconds=0):
    if dt.datetime.now(dt.timezone.utc)+dt.timedelta(seconds=seconds)>=CUTOFF:
        raise RuntimeError("Overnight cutoff or insufficient time")

def quota_module():
    spec=importlib.util.spec_from_file_location("quota",Path(__file__).with_name("overnight-quota-20261130.py"))
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

def allowance():
    before_cutoff(2700)
    used=quota_module().usage(os.environ["CLOUDFLARE_ACCOUNT_ID"],os.getenv("CF_ANALYTICS_TOKEN") or os.environ["CLOUDFLARE_API_TOKEN"])
    remaining=max(0,10000-used)
    print("Verified quota:",remaining,"neurons remaining; estimated complete Shorts:",max(0,remaining-RESERVE)//(MAX_CALLS*PER_CALL),flush=True)
    if remaining<MAX_CALLS*PER_CALL+RESERVE:
        raise RuntimeError("Insufficient verified quota for a full draft")
    return min(MAX_CALLS,(remaining-RESERVE)//PER_CALL)

def install_guard(limit):
    import reference_video as rv
    original=rv.cloudflare_reference_image
    calls=0
    def bounded(prompt,refs,orientation):
        nonlocal calls
        before_cutoff(240)
        if calls>=limit:
            raise RuntimeError("Overnight image request budget exhausted")
        calls+=1
        print("Bounded draft image request",calls,"of",limit,flush=True)
        return original(prompt,refs,orientation)
    rv.cloudflare_reference_image=bounded

def save_draft(code):
    import manual_pipeline as mp
    from drive_handoff import drive_client,create_folder,upload_file,list_children,download_json,download_media
    lang,short,root=mp.settings(code)
    report=mp.read(root/"manual_release_review.json")
    mp.require(short and report.get("passed") is True and report.get("code")==code and report.get("run_id")==os.environ["GITHUB_RUN_ID"],"Invalid draft release review")
    files=[(root/f"short_{lang}.mp4","video_sha256"),(root/f"captions_{lang}.srt","caption_sha256"),(root/f"thumbnail_{lang}.jpg","thumbnail_sha256"),(root/"manual_image_review.json","image_review_sha256")]
    for path,key in files:
        mp.require(mp.digest(path)==report[key],"Reviewed bytes changed")
    before_cutoff(60)
    service=drive_client()
    drafts=create_folder(service,os.environ["GOOGLE_DRIVE_FOLDER_ID"],"Drafts")
    folder=create_folder(service,drafts,code.upper()+"-"+os.environ["GITHUB_RUN_ID"])
    assets=[]
    for path,_ in files:
        before_cutoff(45)
        item=upload_file(service,folder,path)
        with tempfile.TemporaryDirectory() as tmp:
            local=Path(tmp)/path.name
            download_media(service,item["drive_id"],local)
            mp.require(mp.digest(path)==mp.digest(local),"Drive bytes mismatch")
        assets.append(item)
    for name in ("manual_release_review.json","manual_reference.json",f"editorial_packaging_{lang}.json",f"script_{lang}.json","short_brief.json","SHORTS_PLAN.json"):
        path=root/name
        if not path.is_file():raise RuntimeError("Missing draft metadata "+name)
        before_cutoff(30)
        assets.append(upload_file(service,folder,path))
    receipt=root/"DRAFT_READY.json"
    mp.write(receipt,{"draft_only":True,"code":code,"run_id":os.environ["GITHUB_RUN_ID"],"title":report["title"],"description":report["description"],"assets":assets})
    before_cutoff(30)
    upload_file(service,folder,receipt)
    print("DRAFT_VERIFIED=https://drive.google.com/drive/folders/"+folder,flush=True)

def main():
    code=sys.argv[1]
    if code not in ("es","hs"):raise RuntimeError("Only Shorts")
    for key in ("MANUAL_PUBLIC_RELEASE","MANUAL_PRIVATE_TEST","SHORTS_PUBLIC_UPLOAD","KAGGLE_IMAGE_BACKUP","ENABLE_PAID_IMAGE_API"):
        if os.getenv(key)!="false":raise RuntimeError("Unsafe draft environment")
    limit=allowance()
    import shorts_stages as ss
    import manual_pipeline as mp
    install_guard(limit)
    ss.main("init")
    if not (ROOT/"manual_reference.json").is_file():mp.discover(code)
    if not (ROOT/"short_brief.json").is_file():ss.main("catalog")
    ss.main("reserve")
    for stage in ("voice-hi","voice-en","keyframes","kaggle","edit","quality","thumbnails"):
        before_cutoff(180)
        ss.main(stage)
    before_cutoff(180)
    mp.review(code)
    save_draft(code)
if __name__=="__main__":main()
