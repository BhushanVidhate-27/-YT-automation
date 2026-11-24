"""Timestamped public subtitle providers; never fabricate missing captions."""
import json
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

def fetch(vid,api):
    errors=[]
    for name,provider in (("youtube-transcript-api",lambda:api.fetch(vid,languages=["en","hi"]).to_raw_data()),("yt-dlp",lambda:subtitles(vid))):
        try:
            rows=provider()
            if not rows: raise ValueError("Empty transcript")
            return rows,name,errors
        except Exception as exc:
            errors.append({"provider":name,"error":type(exc).__name__})
    return [],None,errors
