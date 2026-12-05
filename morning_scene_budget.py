"""One-off preview: preserve every sentence while limiting image requests."""
def bounded_beats(sentences, cap):
    if not sentences or cap < 1 or any(not s.strip() for s in sentences):
        raise ValueError("Invalid shot budget")
    groups=[[s.strip()] for s in sentences]
    while len(groups)>cap:
        index=min(range(len(groups)-1),key=lambda i:(
            sum(len(s.split()) for s in groups[i]+groups[i+1]),len(groups[i])+len(groups[i+1]),i))
        groups[index:index+2]=[groups[index]+groups[index+1]]
    ret=[" ".join(g) for g in groups]
    assert " ".join(ret)==" ".join(s.strip() for s in sentences)
    return ret

def local_hindi(scenes, work, out):
    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline
    voice=KPipeline(lang_code="h")
    ret=[]; durations=[]
    for i, text in enumerate(scenes,1):
        chunks=[np.asarray(row[2], dtype=np.float32) for row in voice(text,voice="hf_alpha",speed=1.0) if row[2] is not None]
        if not chunks: raise ValueError(f"Missing Hindi narration at scene {i}")
        segment=np.concatenate([*chunks,np.zeros(7200,dtype=np.float32)])
        if not np.isfinite(segment).all() or np.max(np.abs(segment))<.003:
            raise ValueError(f"Invalid Hindi narration at scene {i}")
        ret.append(segment)
        durations.append(len(segment)/24000)
        print(f"Hindi narration {i}/{len(scenes)}",flush=True)
    dest=out/"narration_hi.wav"
    sf.write(dest,np.concatenate(ret),24000,subtype="PCM_16")
    return dest,durations
