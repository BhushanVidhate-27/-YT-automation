from pathlib import Path
import base64,io,json,os,sys,time
import numpy as np
import soundfile as sf
sys.path.insert(0,str(Path('creative/new-shorts-dec05').resolve()))
import shorts_google_voice as g
d=json.loads(Path('creative/lycurgus-hi-dec09/script.json').read_text())
prompt='\n\n'.join(d['lines'])
model=os.environ['GOOGLE_TTS_MODEL'];name=os.environ['GOOGLE_TTS_VOICE_HI']
data={'contents':[{'parts':[{'text':prompt}]}],
 'generationConfig':{'responseModalities':['AUDIO'],
    'speechConfig':{'voiceConfig':{'prebuiltVoiceConfig':{'voiceName':name}}}}}
for i in range(2):
 try: parts=g.request(model,data);break
 except Exception as e:
  if i or not any(x in str(e) for x in ('429','503')):raise
  time.sleep(30)
audio=[]
for part in parts:
 if part.get('thought'):continue
 item=part.get('inlineData',{})
 if not item.get('mimeType','').lower().startswith('audio/'):continue
 blob=base64.b64decode(item['data'],validate=True)
 if blob.startswith(b'RIFF'):
  pcm,r=sf.read(io.BytesIO(blob),dtype='float32');assert r==g.RATE and pcm.ndim==1
 else:pcm=np.frombuffer(blob,dtype='<i2').astype(np.float32)/32768
 audio.append(pcm)
assert audio;p=np.concatenate(audio);active=np.flatnonzero(np.abs(p)>.008)
assert len(active)>g.RATE and np.isfinite(p).all()
p=p[max(0,active[0]-g.RATE//8):min(len(p),active[-1]+g.RATE//6)]
assert 18<len(p)/g.RATE<60
o=Path('voice-long-out');o.mkdir()
(o/'lycurgus.wav').write_bytes(g.wav_bytes(p))
(o/'voice.json').write_text(json.dumps({'duration':len(p)/g.RATE,'model':model,'voice':name}))
print('HI Google narration artifact ready',len(p)/g.RATE,flush=True)
