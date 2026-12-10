from pathlib import Path
import base64,json,os,time
from urllib import request,error
from concurrent.futures import ThreadPoolExecutor
P=Path('creative/morning-hi-dec10')
prompts=json.loads((P/'image-prompts.json').read_text())
OUT=Path('hi-dec10-images');OUT.mkdir(exist_ok=True)
style='Original high-quality illustrated documentary stickman cartoon, strong visual focus, ancient Middle Kingdom Egyptian references where relevant, dark teal shadows, warmly lit golden stone and sand, cinematic composition. No words, symbols for text, signatures, watermark, logo, gore. Keep the subject central so edges can be reframed. Visual brief: '
def gen(a):
 mode,i,s=a
 f=OUT/f'{mode}-{i+1:02}.jpg'
 url='https://api.cloudflare.com/client/v4/accounts/'+os.environ['CLOUDFLARE_ACCOUNT_ID']+'/ai/run/@cf/black-forest-labs/flux-1-schnell'
 payload={'prompt':style+s,'steps':4}
 for retry in range(2):
  try:
   with request.urlopen(request.Request(url,data=json.dumps(payload).encode(),headers={'Authorization':'Bearer '+os.environ['CLOUDFLARE_API_TOKEN'],'Content-Type':'application/json'}),timeout=65) as r:
    raw=r.read()
   if not raw.startswith(b'\xff\xd8'):
    raw=base64.b64decode(json.loads(raw)['result']['image'],validate=True)
   if len(raw)<10000 or not raw.startswith(b'\xff\xd8'):raise RuntimeError('Invalid image')
   f.write_bytes(raw)
   print(f.name,len(raw),flush=True)
   return True
  except error.HTTPError as e:
   print(f.name,'HTTP',e.code,flush=True)
   if e.code not in (500,502,503,504) or retry: raise RuntimeError('Provider blocked') from None
   time.sleep(5)
 return False
for mode, items in prompts.items():
 for i,s in enumerate(items):gen((mode,i,s))
