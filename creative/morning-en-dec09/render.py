import base64,concurrent.futures as cf,io,json,math,os,re,subprocess,sys,urllib.error,urllib.request
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageOps
import numpy as np,soundfile as sf
from kokoro_onnx import Kokoro
mode=sys.argv[1];assert mode in ('long','short')
root=Path(__file__).parent
d=json.loads((root/'manifest.json').read_text())[mode]
out=Path('result')/mode;out.mkdir(parents=True,exist_ok=True)
work=Path('work')/mode;work.mkdir(parents=True,exist_ok=True)
land=mode=='long';w,h=(1280,720) if land else (1080,1920)
ff=24
font='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
account=os.getenv('CF_EN_ACCOUNT','');token=os.getenv('CF_EN_TOKEN','')
assert re.fullmatch('[0-9a-f]{32}',account,re.I) and token
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*a,**k):return None
opener=urllib.request.build_opener(NoRedirect())
def req(text,path):
 if path.exists(): return
 style=('cinematic painterly archaeological documentary re-creation, atmospheric creams, black-teal shadows and warm amber highlights; 16:9 intended crop: central horizontal band contains the action, no lettering' if land else 'cinematic historical archaeology close-up, elegant ochre antique bronze and cool teal palette; centered detail composed for portrait 9:16 crop, no lettering')
 body=json.dumps({'prompt':text+'. '+style+'. No writing, no labels, no watermarks, no surrealism, no gore.','steps':4}).encode()
 request=urllib.request.Request('https://api.cloudflare.com/client/v4/accounts/'+account+'/ai/run/@cf/black-forest-labs/flux-1-schnell',data=body,headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
 try:
  with opener.open(request,timeout=65) as r: raw=r.read(12_000_001)
 except urllib.error.HTTPError as e:
  try:
   data=json.loads(e.read(65536)); codes=[x.get('code') for x in data.get('errors',[])]
  except ValueError:codes=[]
  raise RuntimeError(f'CF_STOP {e.code} {codes}') from None
 except (OSError,TimeoutError):
  raise RuntimeError('CF_STOP NETWORK_ERROR') from None
 if len(raw)>12_000_000: raise RuntimeError('CF_STOP OVERSIZED')
 if not raw.startswith((b'\xff\xd8\xff',b'\x89PNG')):
  try: data=json.loads(raw); raw=base64.b64decode(data.get('result',{}).get('image',''),validate=True)
  except Exception: raise RuntimeError('CF_STOP NOT_AN_IMAGE') from None
 with Image.open(io.BytesIO(raw)) as im:
  im.load()
  if min(im.size)<500:raise RuntimeError('CF_STOP LOW_RESOLUTION')
  Path(path).parent.mkdir(exist_ok=True,parents=True)
  im.convert('RGB').save(path,quality=94)
 print('VISUAL_READY',mode,path.name,flush=True)
def run(args):
 z=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
 if z.returncode:raise RuntimeError((args[0],z.stderr[-1800:]))
 return z.stdout
def st(t):
 x=round(t*100);return f'{x//360000}:{x//6000%60:02}:{x//100%60:02}.{x%100:02}'
tasks=[]
shotdirs=[]
for i,(_,scenes) in enumerate(d['beats']):
 a=[]
 for j,s in enumerate(scenes.split('|')):
  path=work/f'img{i:02}-{j:02}.jpg';tasks.append((s,path));a.append(path)
 shotdirs.append(a)
cv=[]
for i,(txt,brief) in enumerate(d['cover']):
 path=work/f'cover-base{i:02}.jpg';tasks.append((brief,path));cv.append((txt,path))
# Sequential: stop immediately if the authorized free provider declines a request.
for prompt,path in tasks:req(prompt,path)
assert (land and len(tasks)<=36) or (not land and len(tasks)<=14)
def cover(i,xy):
 txt,path=xy
 ww,hh=(1280,720) if land else (1080,1920)
 im=ImageOps.fit(Image.open(path).convert('RGB'),(ww,hh),Image.Resampling.LANCZOS).convert('RGBA')
 ov=Image.new('RGBA',(ww,hh));dr=ImageDraw.Draw(ov)
 if land:
  for x in range(575,ww):dr.line((x,0,x,hh),fill=(10,18,24,int(((x-575)/(ww-575))**.45*220)))
  ix,ys=700,[240,365];maxw=540;maxsz=124
 else:
  for y in range(775):dr.line((0,y,ww,y),fill=(10,18,24,max(0,int(222*(1-y/775)))))
  ix,ys=ww//2,[255,430];maxw=960;maxsz=145
 for j,t in enumerate(txt.split('|')):
  sz=maxsz
  while sz>34:
   f=ImageFont.truetype(font,sz)
   if dr.textlength(t,font=f)<=maxw:break
   sz-=2
  dr.text((ix,ys[j]),t,font=f,anchor='la' if land else 'ma',fill='#FFFFFF' if j==0 else '#FFCE59',stroke_width=4,stroke_fill='#111a21')
 Image.alpha_composite(im,ov).convert('RGB').save(out/f'thumbnail-{i+1}.jpg',quality=95)
for i,xy in enumerate(cv):cover(i,xy)
model=Kokoro('model/kokoro-v1.0.int8.onnx','model/voices-v1.0.bin')
base=0;events=[];jobs=[];timeline=[]
for i,(line,_) in enumerate(d['beats']):
 s=re.split(r'(?<=[.!?])\s+',line)
 full=[];local=0
 for sentence in s:
  phon=sentence.replace('Derinkuyu','Deh-rin-koo-yoo').replace("Turkiye's","Turkey's").replace('Cappadocia','Cap-uh-doh-shuh')
  aud,sr=model.create(phon,voice='am_adam',speed=1.035 if land else 1.09,lang='en-us')
  energy=np.flatnonzero(np.abs(aud)>.007)
  assert len(energy)>sr*.2
  first=max(0,int(energy[0])-sr//30);last=min(len(aud),int(energy[-1])+sr//13)
  aud=aud[first:last];seconds=len(aud)/sr
  words=sentence.split()
  groups=[words[j:j+(5 if land else 4)] for j in range(0,len(words),(5 if land else 4))]
  weights=[sum(len(w) for w in g)+len(g)*2 for g in groups]
  start=0
  for g,q in zip(groups,weights):
   end=start+q
   events.append((base+local+seconds*start/sum(weights),base+local+seconds*end/sum(weights),' '.join(g),'Default'));start=end
  full.extend([aud,np.zeros(round(sr*(.14 if land else .09)),dtype=np.float32)])
  local+=seconds+(.14 if land else .09)
 t=np.concatenate(full); p=work/f'voice-{i:02}.wav';sf.write(p,t,sr)
 frames=math.ceil(len(t)/sr*ff);cap=round(ff*(4.4 if land else 3.5))
 front=60 if i==0 and land else 47 if i==0 else 0
 pre=[front] if front and frames>front+19 else []
 rem=frames-sum(pre); n=max(1,math.ceil(rem/cap),len(shotdirs[i])-len(pre))
 q,r=divmod(rem,n); durations=pre+[q+(j<r) for j in range(n)]
 jobs.append((i,p,frames,durations,shotdirs[i]))
 for j,k in enumerate(durations):timeline.append({'start':base+sum(durations[:j])/ff,'duration':k/ff,'beat':i+1,'image':shotdirs[i][j%len(shotdirs[i])].name})
 base+=frames/ff
 if i==0 and land: events.append((.10,3.7,'ILLUSTRATIVE RECONSTRUCTION','Context'))
 if i in (1,7,9,13,14) and land:events.append((base-frames/ff+.1,min(base,base-frames/ff+3.0),'ILLUSTRATIVE RECONSTRUCTION','Context'))
 if i==1 and not land: events.append((base-frames/ff+.1,min(base,base-frames/ff+2.8),'ILLUSTRATIVE RECONSTRUCTION','Context'))
 print('VOICE_READY',mode,i,round(frames/ff,2),flush=True)
assert len(timeline)>=(30 if land else 8) and timeline[0]['duration']<=3 and max(x['duration'] for x in timeline)<=(4.5 if land else 3.6)
if land:
 assert base>120,f'long draft too brief: {base}'
else:
 assert 20<=base<=65
(out/'timeline.json').write_text(json.dumps(timeline,indent=2))
(out/'metadata.json').write_text(json.dumps({'title':d['title'],'description':d['description']+'\n\nSources:\n'+'\n'.join(d['sources']),'sources':d['sources'],'voice':'Kokoro am_adam','publish_allowed':False,'duration_seconds_target':base},indent=2))
margin=45 if land else 425
fs=36 if land else 60
header=f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,{fs},&H00FFFFFF,&H000000FF,&H00111A20,&H8A111A20,-1,0,0,0,100,100,0,0,1,4,1.9,2,75,100,{margin},1
Style: Context,DejaVu Sans,25,&H007BDBFF,&H000000FF,&H8A132317,&H8A17221A,-1,0,0,0,100,100,2,0,3,5,0,7,50,50,72,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
ass=work/'captions.ass';ass.write_text(header+'\n'.join(f'Dialogue: 0,{st(a)},{st(b)},{style},,0,0,0,,{t}' for a,b,t,style in events))
def clip(job):
 i,a,frames,durations,shots=job
 ins=[]; filt=[]; dest=work/f'group{i:02}.mp4'
 for j,n in enumerate(durations):
  path=work/f'fit{i:02}-{j:02}.jpg';im=ImageOps.fit(Image.open(shots[j%len(shots)]),(w,h),Image.Resampling.LANCZOS,centering=(.5,.50))
  im.save(path,quality=93);ins+=['-i',str(path)]
  z0,z1=[(1.02,1.12),(1.18,1.07),(1.14,1.23),(1.2,1.09)][j%4];x=.56 if j%2 else .45;y=.50
  filt.append(f"[{j}:v]zoompan=z='{z0}+({z1-z0})*on/{max(1,n-1)}':x='(iw-iw/zoom)*{x}':y='(ih-ih/zoom)*{y}':d={n}:s={w}x{h}:fps={ff},setsar=1[v{j}]")
 filt.append(''.join(f'[v{j}]' for j in range(len(durations)))+f'concat=n={len(durations)}:v=1:a=0[v]')
 run(['ffmpeg','-v','error','-y','-nostdin','-filter_complex_threads','2',*ins,'-i',str(a),'-filter_complex',';'.join(filt),'-map','[v]','-map',f'{len(durations)}:a:0','-af','apad','-t',str(frames/ff),'-c:v','libx264','-threads','2','-preset','veryfast','-crf','19','-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-b:a','128k',str(dest)])
 return dest
with cf.ThreadPoolExecutor(max_workers=2) as pool: clips=list(pool.map(clip,jobs))
c=work/'concat.txt';c.write_text(''.join(f"file '{p.name}'\n" for p in clips))
final=out/('derinkuyu-english-long.mp4' if land else 'hero-water-machine-english-short.mp4')
run(['ffmpeg','-v','error','-y','-nostdin','-f','concat','-safe','1','-i',str(c),'-vf',f'ass={ass}','-af','highpass=f=65,loudnorm=I=-16:TP=-1.5:LRA=7','-c:v','libx264','-threads','4','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-c:a','aac','-ar','48000','-b:a','144k','-movflags','+faststart',str(final)])
run(['ffmpeg','-v','error','-xerror','-i',str(final),'-f','null','-'])
ffp=json.loads(run(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(final)]))
assert ffp['streams'][0]['width']==w and ffp['streams'][0]['height']==h and len(ffp['streams'])==2
assert abs(float(ffp['format']['duration'])-base)<2
(out/'verification.json').write_text(json.dumps({'width':w,'height':h,'duration':float(ffp['format']['duration']),'bytes':final.stat().st_size,'cuts':len(timeline),'first_cut':timeline[0]['duration'],'longest_shot':max(x['duration'] for x in timeline),'decoded':True,'publish_allowed':False},indent=2))
cols=3
tw,th=(384,216) if land else (225,400)
grid=Image.new('RGB',(cols*tw,3*(th+28)),'#0a1518');draw=ImageDraw.Draw(grid);fo=ImageFont.truetype(font,14)
for j in range(9):
 t=(j+.47)*base/9;p=work/f'qa{j}.jpg'
 run(['ffmpeg','-v','error','-y','-ss',str(t),'-i',str(final),'-frames:v','1','-vf',f'scale={tw}:{th}',str(p)])
 x,y=j%3*tw,j//3*(th+28);grid.paste(Image.open(p),(x,y));draw.text((x+8,y+th+4),f'{t:.1f}s',font=fo,fill='white')
grid.save(out/'qa-nine-frames.jpg',quality=89)
print('DRAFT_READY',mode,base,final.stat().st_size,flush=True)
