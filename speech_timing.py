"""Provider timing metadata and predicted visemes; never forced acoustic alignment."""
import json
import math
from pathlib import Path


def viseme(symbol):
    if symbol in "bmpʙ":
        return "closed"
    if symbol in "ouɔʊɒw":
        return "round"
    if symbol in "fv":
        return "teeth"
    if symbol in "aeiɑæʌɛɜɪəɐ":
        return "wide"
    if symbol.isspace() or symbol in ".,!?;:ˈˌ":
        return "rest"
    return "open"


def kokoro_events(result, vocab, seconds):
    """Map model duration frames (25 ms each) to supported phoneme symbols."""
    words=[]
    for token in getattr(result,"tokens",None) or []:
        try:
            start=float(token.start_ts)
            end=float(token.end_ts)
            if 0<=start<end<=seconds+.1:
                words.append({"start":start,"end":min(end,seconds),"text":str(token.text)})
        except (AttributeError,TypeError,ValueError):
            continue
    phones=[]
    try:
        dur=result.pred_dur.tolist()
        symbols=[c for c in result.phonemes if c in vocab]
        if len(dur)!=len(symbols)+2:
            return {"words":words,"visemes":[]}
        start=max(0,(float(dur[0])-3)/40)
        for char,frames in zip(symbols,dur[1:-1]):
            end=min(seconds,start+float(frames)/40)
            if end>start:
                phones.append({"start":start,"end":end,"shape":viseme(char)})
            start=end
            if start>=seconds:
                break
    except (AttributeError,TypeError,ValueError):
        phones=[]
    return {"words":words,"visemes":phones}


def edge_word(chunk):
    if chunk.get("type")!="WordBoundary":
        return None
    try:
        start=float(chunk["offset"])/10000000
        end=start+float(chunk["duration"])/10000000
        text=str(chunk["text"]).strip()
        if math.isfinite(start) and math.isfinite(end) and 0<=start<end and text:
            return {"start":start,"end":end,"text":text}
    except (ValueError,TypeError,KeyError):
        pass
    return None


def shift_events(events,offset,maximum,scale=1.0):
    result=[]
    for row in events:
        start=offset+float(row["start"])*scale
        end=min(maximum,offset+float(row["end"])*scale)
        if offset<=start<end:
            result.append({**row,"start":round(start,4),"end":round(end,4)})
    return result


def save(path,words,phones,source,seconds):
    Path(path).write_text(json.dumps({"source":source,"duration_seconds":seconds,
        "words":words,"visemes":phones,"forced_alignment":False},ensure_ascii=False,indent=2),
        encoding="utf-8")


def mouth_frames(events,seconds,fps=12):
    """Sample the model's duration-based predicted mouth shapes on the render clock."""
    frames=[None]*math.ceil(seconds*fps)
    for row in events:
        if row.get("shape") not in ("closed","round","teeth","wide","rest","open"):
            continue
        lo=max(0,round(row["start"]*fps))
        hi=min(len(frames),max(lo+1,round(row["end"]*fps)))
        for i in range(lo,hi):
            frames[i]=row["shape"]
    return frames
