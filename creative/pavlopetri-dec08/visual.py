from pathlib import Path
import base64,json,os,re,urllib.request,urllib.error
d=json.loads(Path('creative/pavlopetri-dec08/draft.json').read_text())
account=os.environ['CF_EN_ACCOUNT'];token=os.environ['CF_EN_TOKEN']
assert re.fullmatch('[0-9a-fA-F]{32}',account) and token
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*a,**k): return None
opener=urllib.request.build_opener(NoRedirect())
out=Path('visuals');out.mkdir(exist_ok=True); report=[]
def read(blob):
    try: return json.loads(blob)
    except (ValueError,UnicodeError): return {}
for i,s in enumerate([s for b in d['beats'] for s in b['shots']],1):
    if i==1:continue
    req=urllib.request.Request(f'https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/@cf/black-forest-labs/flux-1-schnell',data=json.dumps({'prompt':"Cinematic 16:9 landscape composition, high contrast, original historical documentary illustration: "+s+". No text letters labels watermarks treasure or fantasy. Contrasting subject and clear depth, emotionally grounded, physically plausible. Underwater structures are flat low foundations, not tall standing ruins.",'steps':4}).encode(),headers={'Authorization':'Bearer '+token,'Content-Type':'application/json'})
    try:
        with opener.open(req,timeout=50) as r:
            data=r.read(12000001)
            assert len(data)<=12000000
    except urllib.error.HTTPError as e:
        errors=read(e.read(65536)).get('errors',[])
        codes=[a.get('code') for a in errors if isinstance(a,dict)]
        state='FREE_QUOTA_EXHAUSTED' if 3036 in codes or any('free allocation' in str(a.get('message','')).lower() for a in errors if isinstance(a,dict)) else 'HTTP_ERROR'
        report.append([i,state,e.code,codes])
        print('VISUAL_STOP',i,state,e.code,codes,flush=True)
        break
    except (urllib.error.URLError,TimeoutError):
        report.append([i,'TEMPORARY_NETWORK_ERROR'])
        print('VISUAL_STOP',i,'TEMPORARY_NETWORK_ERROR',flush=True)
        break
    if not data.startswith((b'\xff\xd8\xff',b'\x89PNG\r\n\x1a\n')):
        obj=read(data); errs=obj.get('errors',[])
        if errs:
            report.append([i,'MODEL_ERROR',[x.get('code') for x in errs]])
            print('VISUAL_STOP',report[-1],flush=True)
            break
        img=obj.get('result',{}).get('image','')
        data=base64.b64decode(img,validate=True)
    ext='jpg' if data.startswith(b'\xff\xd8\xff') and data.endswith(b'\xff\xd9') else 'png' if data.startswith(b'\x89PNG\r\n\x1a\n') else None
    if not ext:
        report.append([i,'INVALID_IMAGE'])
        print('VISUAL_STOP',report[-1],flush=True)
        break
    (out/f'{i:02}.{ext}').write_bytes(data)
    report.append([i,'IMAGE_GENERATED'])
    print('VISUAL_READY',i,flush=True)
(out/'report.json').write_text(json.dumps(report))
