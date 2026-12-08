from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json, os, re, sys, time, unicodedata
import numpy as np
sys.path.insert(0,str(Path('creative/new-shorts-dec05').resolve()))
import shorts_google_voice as g
lang=sys.argv[1]
assert lang in ('en','hi') and not os.getenv('YOUTUBE_REFRESH_TOKEN')
data=json.loads(Path(f'creative/oetzi-dec08/{lang}.json').read_text())
out=Path('voice-long-out');out.mkdir()
parts=[row['text'].strip() for row in data['beats']]
assert 14<=len(parts)<=24 and all(22<=len(x)<=480 for x in parts)
groups=[parts[i:i+3] for i in range(0,len(parts),3)]
gist=('Conversational documentary narrator, vivid and inviting. Use curiosity, clear emphasis and natural pauses. '
      'Read every supplied word verbatim with no labels or asides. '
      + ('Use natural conversational Indian Hindi like telling a friend an eerie true story. Start quietly, emphasize the age reveal, pause after every full sentence, do not overact. Pronounce ओट्सी as OHT-see.' if lang=='hi' else 'Natural English, lightly playful. Ju/’hoansi sounds like JOO-hoahn-see and Ur sounds like oor.'))
def retry(fn):
    for i in range(3):
        try:return fn()
        except Exception as e:
            if i==2 or not any(f'HTTP {k}' in str(e) for k in (429,500,502,503,504)):raise
            time.sleep(3+5*i)
def trim(p):
    active=np.flatnonzero(np.abs(p)>.009)
    if not len(active):raise ValueError('silent narration')
    return p[max(0,int(active[0])-g.RATE//12):min(len(p),int(active[-1])+g.RATE//9)]
def nrm(text):
    return unicodedata.normalize('NFD',g.normalize(text)).replace('़','')
def task(idx,beats):
    ss=[re.split(r'(?<=[।!?\.])\s+',x) for x in beats]
    lines=[x for group in ss for x in group]
    local=[]
    def say(words):
        return retry(lambda:g.generate_full(words,lang,minimum_seconds=5,maximum_seconds=59,performance=gist))
    try:
        pcm,model,name=say(lines)
        chunk,_=g.split_aligned(pcm,lines,retry(lambda:g.measure(pcm,lines)),normalize_for=nrm)
        chunks=iter(chunk)
        for group in ss:
            arr=[]; intervals=[]; start=0
            for j,line in enumerate(group):
                a=trim(next(chunks))
                stop=start+len(a)
                intervals.append({'text':line,'start':start/g.RATE,'end':stop/g.RATE})
                arr.append(a)
                if j+1<len(group):
                    arr.append(np.zeros(round(g.RATE*.28),dtype=np.float32))
                    stop+=len(arr[-1])
                start=stop
            local.append((np.concatenate(arr),intervals))
    except Exception as e:
        print(f'Group {idx+1}: sentence alignment fallback: {e}',flush=True)
        local=[]
        for cl in ss:
            pcm,model,name=say(cl)
            p=trim(pcm); end=len(p)/g.RATE
            totals=sum(len(x) for x in cl); prev=0; intervals=[]
            for line in cl:
                nxt=prev+len(line)
                intervals.append({'text':line,'start':end*prev/totals,'end':end*nxt/totals})
                prev=nxt
            local.append((p,intervals))
    for i,(clip,cues) in enumerate(local,idx*3+1):
        (out/f'{i:02}.wav').write_bytes(g.wav_bytes(clip))
        (out/f'{i:02}.json').write_text(json.dumps({'cues':cues,'duration':len(clip)/g.RATE,'voice':name,'model':model},ensure_ascii=False))
        print(f'VOICE_READY {lang} {i:02} {len(clip)/g.RATE:.2f}s',flush=True)
with ThreadPoolExecutor(max_workers=2) as pool:
    for f in [pool.submit(task,i,b) for i,b in enumerate(groups)]:f.result()
assert len(list(out.glob('*.wav')))==len(parts)
