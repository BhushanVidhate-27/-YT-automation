from pathlib import Path
import base64,io,json,os,time
import requests,numpy as np,soundfile as sf
ROOT=Path('creative/dec10-hi-stone-dating')
OUT=Path('stone-dating-voice')
OUT.mkdir(exist_ok=True)
script=json.loads((ROOT/'script.json').read_text())
items=[(f'chapter-{i:02}',v,15,74) for i,v in enumerate(script,1)]
reports={}
for name, lines, min_s, max_s in items:
    wave=OUT/(name+'.wav')
    if wave.exists(): continue
    for i, model in enumerate(('gemini-3.8-flash-lite-tts','gemini-3.8-flash-tts')):
        try:
            r=requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent',headers={'x-goog-api-key':os.environ['GEMINI_API_KEY']},json={'contents':[{'parts':[{'text':'Narrate the following exact Hindi words only, sounding like a relaxed Indian storyteller speaking to a friend. Use natural pauses after periods and before punchlines. Do not read this direction.\n\n'+'\n\n'.join(lines)}]}],'generationConfig':{'responseModalities':['AUDIO'],'speechConfig':{'voiceConfig':{'prebuiltVoiceConfig':{'voiceName':'Kore'}}}}},timeout=(10,110),allow_redirects=False)
            if r.status_code!=200: raise RuntimeError('Google HTTP '+str(r.status_code))
            c=r.json()['candidates'][0]
            if c.get('finishReason','STOP')!='STOP': raise RuntimeError('Incomplete audio')
            clips=[]
            for p in c['content']['parts']:
                v=p.get('inlineData',{})
                if p.get('thought') or not v.get('mimeType','').lower().startswith('audio/'): continue
                b=base64.b64decode(v['data'],validate=True)
                if b.startswith(b'RIFF'):
                    pcm, rate=sf.read(io.BytesIO(b),dtype='float32')
                    if rate!=24000 or pcm.ndim!=1: raise RuntimeError('Unexpected WAV format')
                else: pcm=np.frombuffer(b,dtype='<i2').astype(np.float32)/32768
                clips.append(pcm)
            if not clips: raise RuntimeError('No audio')
            pcm=np.concatenate(clips); active=np.flatnonzero(np.abs(pcm)>.008)
            if len(active)<24000 or not np.isfinite(pcm).all(): raise RuntimeError('Invalid speech')
            pcm=pcm[max(0,active[0]-2400):min(len(pcm),active[-1]+4200)]
            duration=len(pcm)/24000
            if not min_s<duration<max_s: raise RuntimeError('Unexpected duration '+str(round(duration,2)))
            sf.write(wave,pcm,24000,subtype='PCM_16')
            reports[name]={'duration':duration,'model':model,'voice':'Kore'}
            (OUT/'report.json').write_text(json.dumps(reports))
            print(name, round(duration,2),model,flush=True)
            break
        except (RuntimeError,ValueError,KeyError,IndexError,requests.RequestException) as e:
            print(name,type(e).__name__,str(e) if isinstance(e,RuntimeError) else '',flush=True)
            if i==0: time.sleep(14)
    time.sleep(4)
if not all((OUT/(name+'.wav')).exists() for name,*_ in items): raise SystemExit('Partial narration preserved')
