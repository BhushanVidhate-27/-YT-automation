"""Timestamped public subtitle providers; never fabricate missing captions."""
import json
import math
import os
import re
import time
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

def parse_json3(data):
    rows=[]
    for event in data.get("events",[]):
        text="".join(s.get("utf8","") for s in event.get("segs",[])).strip()
        start=event.get("tStartMs",0)/1000
        duration=event.get("dDurationMs",0)/1000
        if text and duration>0 and start>=0:
            rows.append({"text":text,"start":start,"duration":duration})
    if not rows: raise ValueError("Empty timestamped subtitles")
    return rows

def subtitles(vid):
    with TemporaryDirectory() as d:
        subprocess.run(["yt-dlp","--skip-download","--no-playlist","--write-subs","--write-auto-subs","--sub-langs","en,hi,en-orig,hi-orig","--sub-format","json3","--socket-timeout","15","--retries","1","-o",str(Path(d)/"ref"),"https://www.youtube.com/watch?v="+vid],check=True,capture_output=True,timeout=90)
        for path in sorted(Path(d).glob("*.json3")):
            try: return parse_json3(json.loads(path.read_text(encoding="utf-8")))
            except (ValueError,TypeError): continue
    raise ValueError("No usable public subtitle track")

def validate_rows(rows):
    if not isinstance(rows,list) or not rows:
        raise ValueError("Empty transcript")
    last=-1
    for row in rows:
        if not isinstance(row.get("text"),str) or not row["text"].strip():
            raise ValueError("Empty caption text")
        start,duration=float(row["start"]),float(row["duration"])
        if not math.isfinite(start) or not math.isfinite(duration) or start<0 or duration<=0 or start<last:
            raise ValueError("Invalid caption timing")
        last=start
    return rows

class HostedError(RuntimeError):
    def __init__(self,category):
        super().__init__(category)
        self.category=category

def hosted(vid):
    import requests
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}",vid):
        raise ValueError("Invalid video ID")
    headers={"x-api-key":os.environ["SUPADATA_API_KEY"]}
    url="https://api.supadata.ai/v1/transcript"
    def get(path,params=None):
        r=requests.get(path,headers=headers,params=params,timeout=30,allow_redirects=False)
        if r.status_code not in (200,202):
            raise HostedError({401:"hosted_auth",403:"hosted_forbidden",402:"hosted_quota",429:"hosted_rate_limit",206:"hosted_no_captions",404:"hosted_not_found"}.get(r.status_code,"hosted_http_error"))
        return r.json()
    data=get(url,{"url":"https://www.youtube.com/watch?v="+vid,"text":"false","mode":"native"})
    if data.get("jobId"):
        job=data["jobId"]
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}",job):
            raise ValueError("Invalid hosted job ID")
        for _ in range(15):
            time.sleep(2)
            data=get(url+"/"+job)
            if data.get("status")=="completed":
                data=data.get("result",data)
                break
            if data.get("status")=="failed":
                raise HostedError("hosted_job_failed")
        else:
            raise HostedError("hosted_job_timeout")
    chunks=data.get("content")
    if not isinstance(chunks,list):
        raise ValueError("Expected timestamped hosted transcript")
    rows=[{"text":c["text"],"start":float(c["offset"])/1000,"duration":float(c["duration"])/1000} for c in chunks]
    return validate_rows(rows)

def diagnose(exc):
    if isinstance(exc,HostedError):
        return exc.category
    # Only emit allowlisted categories, never raw command output or URLs.
    if type(exc).__name__ in ("RequestBlocked","IpBlocked"):
        return "youtube_request_blocked"
    if isinstance(exc,subprocess.TimeoutExpired):
        return "provider_timeout"
    if isinstance(exc,subprocess.CalledProcessError):
        msg=(exc.stderr or b"")
        if isinstance(msg,bytes): msg=msg.decode("utf-8","replace")
        msg=msg.lower()
        if any(x in msg for x in ("sign in to confirm","not a bot","http error 429","ip address")):
            return "youtube_access_challenge"
        if "403" in msg: return "http_403"
        if "no subtitles" in msg or "no automatic captions" in msg: return "no_subtitles"
        if "javascript runtime" in msg: return "javascript_runtime"
        if "video unavailable" in msg: return "video_unavailable"
        return "yt_dlp_command_failed"
    return "invalid_or_unavailable_transcript"

def fetch(vid,api):
    errors=[]
    # Explicitly configured hosted provider is preferred; native mode only.
    providers=[("supadata",lambda:hosted(vid))] if os.getenv("SUPADATA_API_KEY") else [
        ("youtube-transcript-api",lambda:api.fetch(vid,languages=["en","hi"]).to_raw_data()),("yt-dlp",lambda:subtitles(vid))]
    for name,provider in providers:
        try:
            rows=provider()
            return validate_rows(rows),name,errors
        except Exception as exc:
            errors.append({"provider":name,"error":type(exc).__name__,"category":diagnose(exc)})
            if name=="supadata" and diagnose(exc) not in ("hosted_auth","hosted_quota","hosted_rate_limit"):
                time.sleep(1.1)
    return [],None,errors
