from pathlib import Path
import json, sys, os, time
sys.path.insert(0,str(Path("creative/new-shorts-dec05").resolve()))
import ancient_image_short as s
import shorts_google_voice as g
lang=sys.argv[1]
assert lang in ("en","hi") and not os.getenv("YOUTUBE_REFRESH_TOKEN")
data=json.loads(Path("creative/manual-dec08/narration.json").read_text())[lang]
out=Path("voice-out");out.mkdir()
b=dict(language=lang,beats=[dict(narration=x) for x in data["lines"]])
try:
    voice,info=s.google_voice(b,out)
    for i,line in enumerate(data["lines"],1):
        voice(line,out/f"line{i:02}.wav")
except Exception as e:
    print("Full narration alignment failed:",str(e)[:250],flush=True)
    for f in out.glob('line*.wav'):f.unlink()
    info={}
    import inspect
    fn=inspect.getsource(g.generate_full).replace("5<=minimum_seconds","1<=minimum_seconds")
    exec(fn,g.__dict__)
    for i,line in enumerate(data["lines"],1):
        pcm,model,name=g.generate_full([line],lang,minimum_seconds=1,maximum_seconds=14,performance="Natural, lively documentary storyteller. Read exactly the provided words. No extra words. In Hindi use natural Indian pronunciation.")
        (out/f"line{i:02}.wav").write_bytes(g.wav_bytes(pcm))
        info=dict(provider="Google Gemini TTS",model=model,voice=name)
        time.sleep(1)
(out/"voice.json").write_text(json.dumps(info))
