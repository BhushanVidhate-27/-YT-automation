from pathlib import Path
import base64, io, json, os, sys, time
import numpy as np
import soundfile as sf
sys.path.insert(0,str(Path('creative/new-shorts-dec05').resolve()))
import shorts_google_voice as g
d=json.loads(Path('creative/pavlopetri-dec08/draft.json').read_text())
o=Path('voice-long-out');o.mkdir(exist_ok=True)
model=os.environ['GOOGLE_TTS_MODEL']; voice='Charon'
targets=[int(n) for n in os.getenv('PAV_VOICE_MISSING','3,4,5,6,7,8').split(',')]
for i in [(n-1)*2 for n in targets]:
    text='\n\n'.join(x['text'] for x in d['beats'][i:i+2])
    if i==10: text=text.replace('New visits revealed buildings the first survey hadn’t mapped.', 'Later surveys mapped additional buildings.')
    if i==12: text=text.replace('So what put a town under the sea?', 'So how did the streets end up underwater?')
    if i==2: text=text.replace('Pavlopetri','Pav-loh-PEH-tree')
    payload={'contents':[{'parts':[{'text':text}]}],'generationConfig':{'responseModalities':['AUDIO'],'speechConfig':{'voiceConfig':{'prebuiltVoiceConfig':{'voiceName':voice}}}}}
    try:
        models=[model,'gemini-3.8-flash-lite-tts'] if (i//2)%2==0 else ['gemini-3.8-flash-lite-tts',model]
        for k,active_model in enumerate(models):
            try:
                parts=g.request(active_model,payload)
                break
            except Exception as e:
                if k or not any('HTTP '+str(x) in str(e) for x in (429,500,502,503,504)):raise
                time.sleep(10)
        values=[]
        for part in parts:
            x=part.get('inlineData',{})
            if part.get('thought') or not x.get('mimeType','').lower().startswith('audio/'):continue
            b=base64.b64decode(x['data'],validate=True)
            if b.startswith(b'RIFF'):
                ar,sr=sf.read(io.BytesIO(b),dtype='float32')
                assert sr==g.RATE and ar.ndim==1
            else: ar=np.frombuffer(b,dtype='<i2').astype(np.float32)/32768
            values.append(ar)
        p=np.concatenate(values);active=np.flatnonzero(np.abs(p)>.008)
        assert len(active)>g.RATE and np.isfinite(p).all()
        p=p[max(0,active[0]-g.RATE//8):min(len(p),active[-1]+g.RATE//6)]
        assert 9<len(p)/g.RATE<60
        (o/f'{i//2+1:02}.wav').write_bytes(g.wav_bytes(p))
        print('GOOGLE_VOICE_READY',i//2+1,len(p)/g.RATE,flush=True)
    except Exception as e:
        print('GOOGLE_VOICE_NOT_READY',i//2+1,type(e).__name__,flush=True)
        if 'HTTP 429' in str(e):time.sleep(16)
assert len(list(o.glob('*.wav')))==len(targets)
