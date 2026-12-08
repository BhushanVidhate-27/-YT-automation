from pathlib import Path
import sys,json,time,re,os
import numpy as np
sys.path.insert(0,str(Path('creative/new-shorts-dec05').resolve()))
import shorts_google_voice as g
p=Path('voice-long-out');p.mkdir()
d=json.loads(Path('creative/dirty-water-dec08/hi.json').read_text())
start=int(os.getenv('RESUME_AT','16')); end=int(os.getenv('RESUME_END',str(len(d['beats']))))
beats=[(i,d['beats'][i-1]['text']) for i in range(start,end+1)]
def retry(words):
 for k in range(2):
  try:
   return g.generate_full(words,'hi',minimum_seconds=5,maximum_seconds=59,performance='Speak exactly these Hindi lines, like a curious, down-to-earth storyteller talking to a friend. Natural pauses after each sentence, a noticeable one-second pause between paragraphs. Slightly slower than normal, expressive but not loud. अतलित याम sounds like At-leet Yaam. Do not read out instructions.')
  except Exception as e:
   if k==1 or 'HTTP 429' not in str(e):raise
   print(f'RETRY_TTS {e}',flush=True)
   time.sleep(70)
def regions(pcm,lines,slow=.015):
 rate=g.RATE; h=rate//100
 levels=np.abs(pcm[:len(pcm)//h*h]).reshape(-1,h).max(axis=1)
 active=np.flatnonzero(levels>.009)
 assert len(active)>50
 lo,hi=int(active[0]),int(active[-1])+1
 sizes=[max(2,len(re.sub('[^\\w\\s]','',text))) for text in lines]; total=sum(sizes)
 cuts=[max(0,lo-7)]; done=0
 for j,sz in enumerate(sizes[:-1]):
  done+=sz; at=lo+(hi-lo)*done/total
  radius=min(110,(hi-lo)*sz/total*.35,(hi-lo)*sizes[j+1]/total*.28)
  lower=max(cuts[-1]+40,int(at-radius)); upper=min(hi-40,int(at+radius))
  low=levels[lower:upper]
  if lower>=upper: cut=int(at)
  else:
   en=np.convolve(low,np.ones(9)/9,mode='same')
   score=en+np.abs(np.arange(lower,upper)-at)*slow/100
   score[:5]+=1;score[-5:]+=1
   cut=lower+int(np.argmin(score))
  cuts.append(cut)
 cuts.append(min(len(levels),hi+10))
 return [x*h for x in cuts]
failed=[]
for j in range(0,len(beats),3):
 batch=beats[j:j+3]; texts=[t for _,t in batch]
 try:
  pcm,model,voice=retry(texts)
  bounds=regions(pcm,texts)
  for k,(i,t) in enumerate(batch):
   a=pcm[bounds[k]:bounds[k+1]]
   clauses=re.split(r'(?<=[।!?\.])\s+',t)
   q=regions(a,clauses,slow=.045)
   cs=[dict(text=x,start=q[j]/g.RATE,end=q[j+1]/g.RATE) for j,x in enumerate(clauses)]
   (p/f'{i:02}.wav').write_bytes(g.wav_bytes(a))
   (p/f'{i:02}.json').write_text(json.dumps(dict(cues=cs,voice=voice,model=model,duration=len(a)/g.RATE),ensure_ascii=False))
   print(f'VOICE_READY hi {i:02} {len(a)/g.RATE:.2f}s',flush=True)
 except Exception as e:
  print(f'VOICE_FAILED {batch[0][0]} {type(e).__name__}: {e}',flush=True)
  failed += [i for i,_ in batch]
  if 'HTTP 429' in str(e):break
 time.sleep(38)
assert not failed,failed
