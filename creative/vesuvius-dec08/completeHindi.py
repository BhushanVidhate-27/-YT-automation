import base64,io,json,os,sys,time
from pathlib import Path
import numpy as np
import soundfile as sf
sys.path.insert(0,str(Path("creative/new-shorts-dec05").resolve()))
import shorts_google_voice as g
rows=json.loads(Path("creative/vesuvius-dec08/hi.json").read_text())["beats"]
out=Path("voice-long-out");out.mkdir()
groups=[(1,3),(7,9),(13,15),(16,18),(19,21),(22,24)]
name=os.environ["GOOGLE_TTS_VOICE_HI"];model=os.environ["GOOGLE_TTS_MODEL"]
def run(text):
 data={"contents":[{"parts":[{"text":text}]}],"generationConfig":{"responseModalities":["AUDIO"],"speechConfig":{"voiceConfig":{"prebuiltVoiceConfig":{"voiceName":name}}}}}
 for attempt in range(2):
    try: raw=g.request(model,data); break
    except Exception as e:
     if attempt or not any(x in str(e) for x in ["429","503"]): raise
     time.sleep(33)
 acc=[]
 for p in raw:
  if p.get("thought"):continue
  o=p.get("inlineData",{})
  if not o.get("mimeType","").lower().startswith("audio/"): continue
  b=base64.b64decode(o["data"],validate=True)
  if b.startswith(b"RIFF"):
   x,rate=sf.read(io.BytesIO(b),dtype="float32");assert x.ndim==1 and rate==g.RATE
  else:x=np.frombuffer(b,dtype="<i2").astype(np.float32)/32768
  acc.append(x)
 if not acc:raise RuntimeError("No Google audio")
 p=np.concatenate(acc); ns=np.flatnonzero(np.abs(p)>.008)
 if not len(ns): raise RuntimeError("Google audio is silent")
 p=p[max(0,ns[0]-g.RATE//12):min(len(p),ns[-1]+g.RATE//7)]
 assert np.isfinite(p).all() and 16<len(p)/g.RATE<95
 return p
bad=[]
for i,j in groups:
 try:
  text="\n\n".join(x["text"] for x in rows[i-1:j])
  result=run(text)
  (out/f"hindi-{i:02}-{j:02}.wav").write_bytes(g.wav_bytes(result))
  (out/f"hindi-{i:02}-{j:02}.json").write_text(json.dumps({"first_beat":i,"last_beat":j,"voice":name,"model":model,"duration":len(result)/g.RATE},ensure_ascii=False))
  print("HINDI_GROUP_READY",i,j,len(result)/g.RATE,flush=True)
 except Exception as e:
  print("HINDI_GROUP_HELD",i,j,type(e).__name__,str(e)[:100],flush=True);bad.append([i,j])
 time.sleep(12)
assert not bad,bad
