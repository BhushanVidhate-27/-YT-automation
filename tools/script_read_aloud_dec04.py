import json,pathlib,subprocess,wave
import numpy as np
from kokoro import KPipeline
OUT=pathlib.Path('script-listening'); OUT.mkdir(exist_ok=True)
SAMPLES={
'en': {
 'code':'a','voice':'am_michael','labels':['Original script.','Edited script.'],
 'old':'Soon, sturdy circular discs were adapted for moving heavy transport. Moving goods across long distances suddenly became much easier now. A simple rotating wooden disc forever changed human history completely.',
 'new':"A potter keeps their hands in place while the clay turns. A cart wheel turns so the load can move. One spins the work. The other rolls the load."
 },
'hi': {
 'code':'h','voice':'hf_alpha','labels':['पुरानी स्क्रिप्ट।','सुधरी हुई स्क्रिप्ट।'],
 'old':'प्राकृतिक बालों के बिना, ठंड की रातों में जीवित रहना बहुत कठिन था। पहले सिले हुए कपड़े की सटीक तारीख आज भी पूरी तरह अज्ञात है। समझदार सिलाई ने कमजोर इंसानों को कठोर जलवायु में भी जीवित रखा।',
 'new':'खाल लपेट लो। पर हवा चली तो खाल पकड़ोगे या दोनों हाथों से काम करोगे? पहला कपड़ा कब सिला गया, हम नहीं जानते। लेकिन सिलाई से खाल को जगह पर रखना आसान था।'
 }
}
SR=24000
def speak(pipe,text,voice):
    pieces=[]
    for x in pipe(text,voice=voice,speed=.97):
        y=x.audio if hasattr(x,'audio') else x[2]
        if y is not None:
            if hasattr(y,'detach'): y=y.detach().cpu().numpy()
            pieces.append(np.ascontiguousarray(y,dtype='float32').reshape(-1))
    if not pieces: raise RuntimeError("Empty speech")
    return np.concatenate(pieces)
def write(path,pcm):
    with wave.open(str(path),'wb') as f:
        f.setparams((1,2,SR,0,"NONE","not compressed")); f.writeframes((np.clip(pcm,-.99,.99)*32767).astype('<i2').tobytes())
def hush(seconds):
    return np.zeros(round(seconds*SR),dtype=np.float32)
for lng,s in SAMPLES.items():
    voice=s['voice']
    pipe=KPipeline(lang_code=s['code'],repo_id='hexgrad/Kokoro-82M')
    a,b,z,y = [speak(pipe,x,voice) for x in [s['labels'][0],s['old'],s['labels'][1],s['new']]]
    wavefile=OUT/f'script-read-aloud-{lng}.wav'
    mp3=OUT/f'script-read-aloud-{lng}.mp3'
    write(wavefile,np.concatenate((a,hush(.40),b,hush(1.05),z,hush(.40),y,hush(.20))))
    subprocess.run(['ffmpeg','-y','-loglevel','error','-i',str(wavefile),'-af','loudnorm=I=-17:TP=-1.5:LRA=10','-c:a','libmp3lame','-b:a','96k',str(mp3)],check=True)
    subprocess.run(['ffmpeg','-v','error','-xerror','-i',str(mp3),'-f','null','-'],check=True)
    wavefile.unlink()
    print("MATCHED_VOICE_SCRIPT_AUDITION",lng,voice,round(len(b)/SR,2),round(len(y)/SR,2),flush=True)
(OUT/'script-read-aloud-transcript.json').write_text(json.dumps(SAMPLES,ensure_ascii=False,indent=2),encoding='utf-8')
