from pathlib import Path
import base64,io,json,os,sys,time
import numpy as np
import soundfile as sf
sys.path.insert(0,str(Path('creative/new-shorts-dec05').resolve()))
import shorts_google_voice as g
d=json.loads(Path('creative/uros-floating-island-dec08/draft.json').read_text())
out=Path('voice-out');out.mkdir()
models=['gemini-3.8-flash-lite-tts','gemini-3.8-flash-tts']
for i,model in enumerate(models):
    text='\n\n'.join(x['line'] for x in d['scenes'][i*4:i*4+4])
    payload={'contents':[{'parts':[{'text':text}]}],'generationConfig':{'responseModalities':['AUDIO'],'speechConfig':{'voiceConfig':{'prebuiltVoiceConfig':{'voiceName':'Charon'}}}}}
    for j in range(2):
        try:
            parts=g.request(model,payload)
            break
        except Exception as e:
            if j or not any(x in str(e) for x in ('429','503','500','504')):raise
            time.sleep(24)
    audio=[]
    for part in parts:
        item=part.get('inlineData',{})
        if part.get('thought') or not item.get('mimeType','').lower().startswith('audio/'):continue
        blob=base64.b64decode(item['data'],validate=True)
        if blob.startswith(b'RIFF'):
            p,s=sf.read(io.BytesIO(blob),dtype='float32')
            assert s==g.RATE and p.ndim==1
        else:p=np.frombuffer(blob,dtype='<i2').astype(np.float32)/32768
        audio.append(p)
    p=np.concatenate(audio);a=np.flatnonzero(np.abs(p)>.008)
    assert len(a)>g.RATE and np.isfinite(p).all()
    p=p[max(0,a[0]-g.RATE//12):min(len(p),a[-1]+g.RATE//8)]
    assert 15<len(p)/g.RATE<55
    (out/f'{i+1:02}.wav').write_bytes(g.wav_bytes(p))
    print('CHARON_READY',i+1,round(len(p)/g.RATE,2),flush=True)
