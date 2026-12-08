import base64,io,json,os,re,sys,time,wave
from pathlib import Path
import numpy as np
import soundfile as sf
sys.path.insert(0,str(Path("creative/new-shorts-dec05").resolve()))
import shorts_google_voice as g
d=json.loads(Path("creative/oetzi-dec08/en.json").read_text())
out=Path("voice-long-out");out.mkdir(exist_ok=True)
groups=[[20]]
def prepare(words):
    model=os.environ["GOOGLE_TTS_MODEL"]
    name=os.environ["GOOGLE_TTS_VOICE_EN"]
    prompt=("Read just the text below. Warm, conversational English documentary narration at normal pace, ready for a final thought. "
        "Pronounce Ötzi OHT-see. Natural pauses after sentences. No extra words or sounds.\n\n"+"\n\n".join(words))
    payload={"contents":[{"parts":[{"text":prompt}]}], "generationConfig":{"responseModalities":["AUDIO"],"speechConfig":{"voiceConfig":{"prebuiltVoiceConfig":{"voiceName":name}}}}}
    parts=g.request(model,payload)
    waves=[]
    for x in parts:
        if x.get("thought"): continue
        i=x.get("inlineData",{}); m=i.get("mimeType","")
        if not m.lower().startswith("audio/"): continue
        b=base64.b64decode(i["data"],validate=True)
        if b.startswith(b"RIFF"):
            a,r=sf.read(io.BytesIO(b),dtype="float32"); assert r==g.RATE and a.ndim==1
        else:
            a=np.frombuffer(b,dtype="<i2").astype(np.float32)/32768
        waves.append(a)
    if not waves: raise RuntimeError("No Google audio")
    a=np.concatenate(waves)
    assert np.isfinite(a).all()
    active=np.flatnonzero(np.abs(a)>.008)
    if len(active) < g.RATE*.2: raise RuntimeError("Google audio silent")
    t=a[max(0,active[0]-g.RATE//10):min(len(a),active[-1]+g.RATE//7)]
    est=len(" ".join(words).split())/2.55
    print(f"AUDIO_RAW={len(a)/g.RATE:.2f} AUDIO_ACTIVE={len(t)/g.RATE:.2f} EST={est:.1f}",flush=True)
    if not .52*est <= len(t)/g.RATE <= 1.55*est+1: raise RuntimeError("Voiced duration outside natural bounds")
    return t
def attempt(q):
    try: return prepare(q)
    except Exception as e:
        if "HTTP 429" not in str(e): raise
        time.sleep(28); return prepare(q)
def split(a,texts):
    cuts=[0]; n=len(a); block=g.RATE//100
    env=np.abs(a[:len(a)//block*block]).reshape(-1,block).max(1)
    sizes=[len(s.split()) for s in texts]; acc=0
    for k,sz in enumerate(sizes[:-1]):
        acc+=sz; center=int(acc/sum(sizes)*len(env)); spread=min(94,round((n/block)*(min(sz,sizes[k+1]))/sum(sizes)*.42))
        lo=max(cuts[-1]//block+35,center-spread); hi=min(center+spread,len(env)-35)
        if lo>=hi: cut=center
        else:
            smooth=np.convolve(env[lo:hi],np.ones(9)/9,mode="same")
            smooth[:5]+=1;smooth[-5:]+=1
            smooth+=np.abs(np.arange(lo,hi)-center)*.00045
            cut=lo+int(np.argmin(smooth))
        cuts.append(cut*block)
    cuts.append(n)
    return cuts
failed=[]
for ib,gp in enumerate(groups):
    words=[d["beats"][i-1]["text"] for i in gp]
    try:
        audio=attempt(words)
        # Match actual Google scene transcript when available; preserve audio otherwise.
        clauses=[[s for s in re.split(r"(?<=[.!?])\s+",word) if s] for word in words]
        flat=[s for ss in clauses for s in ss]
        split_audio=None
        try:
            split_audio,_=g.split_aligned(audio,flat,g.measure(audio,flat))
        except Exception as e:
            print(f"Alignment unavailable for group {ib+1}; retained verified-duration audio",flush=True)
        if split_audio is not None:
            ci=0;clips=[]
            for ss in clauses:
                ch=split_audio[ci:ci+len(ss)];ci+=len(ss)
                parts=[];cues=[];off=0
                for l,(q,s) in enumerate(zip(ch,ss)):
                    cues.append({"text":s,"start":off/g.RATE,"end":(off+len(q))/g.RATE});off+=len(q);parts.append(q)
                    if l+1<len(ss):parts.append(np.zeros(round(.23*g.RATE),np.float32));off+=len(parts[-1])
                clips.append((np.concatenate(parts),cues))
        else:
            bounds=split(audio,words);clips=[]
            for i,ss in enumerate(clauses):
                q=audio[bounds[i]:bounds[i+1]]
                bc=split(q,ss);clips.append((q,[{"text":s,"start":bc[j]/g.RATE,"end":bc[j+1]/g.RATE} for j,s in enumerate(ss)]))
        for beat,(q,cu) in zip(gp,clips):
            assert 6<len(q)/g.RATE<27
            (out/f"{beat:02}.wav").write_bytes(g.wav_bytes(q))
            (out/f"{beat:02}.json").write_text(json.dumps({"cues":cu,"duration":len(q)/g.RATE,"voice":os.environ["GOOGLE_TTS_VOICE_EN"],"model":os.environ["GOOGLE_TTS_MODEL"]},ensure_ascii=False))
            print("EN_BEAT_READY",beat,round(len(q)/g.RATE,2),flush=True)
    except Exception as e:
        print("EN_GROUP_FAILED",gp,type(e).__name__,str(e)[:95],flush=True);failed.extend(gp)
    time.sleep(6)
assert not failed,failed
