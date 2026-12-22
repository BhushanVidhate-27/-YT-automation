"""Continuous, single-request narration and measured scene boundaries for V1.

Google audio is retained intact; scene WAVs are exact consecutive slices, with
only final frame padding. Alignment is audio-derived, not a word-count guess.
A rejected Google track must never be mixed with a fallback voice.
"""
import base64
import hashlib
import io
import json
import math
import os
import re
import unicodedata
import wave
from pathlib import Path

import numpy as np
import requests
import soundfile as sf

RATE=24000
FPS=24
MODEL="gemini-3.8-flash-tts"
ALIGN_MODEL="gemini-3.5-flash-lite"
ROOT="https://generativelanguage.googleapis.com/v1beta/models"
VOICE="Charon"

class VoiceUnavailable(RuntimeError):
    def __init__(self, message, *, code="voice_unavailable", status=None):
        super().__init__(message)
        self.code=code
        self.status=status

def request(model,payload):
    key=os.getenv("GEMINI_API_KEY","").strip()
    if not key:raise VoiceUnavailable("Missing Gemini API key", code="voice_credentials")
    if not re.fullmatch(r"gemini-[a-zA-Z0-9.-]+",model):
        raise ValueError("Invalid voice model")
    try:
        response=requests.post(ROOT+"/"+model+":generateContent",
            headers={"x-goog-api-key":key,"Content-Type":"application/json"},
            json=payload,timeout=(10,120),allow_redirects=False)
        if response.status_code!=200:
            raise VoiceUnavailable("Google voice/alignment HTTP "+str(response.status_code),
                                   code="voice_http", status=response.status_code)
        candidate=response.json()["candidates"][0]
        if candidate.get("finishReason","STOP")!="STOP":
            raise VoiceUnavailable("Incomplete Google response", code="voice_incomplete")
        return candidate["content"]["parts"]
    except (requests.Timeout,requests.ConnectionError):
        raise VoiceUnavailable("Google audio connection interrupted", code="voice_network") from None
    except (requests.RequestException,KeyError,IndexError,TypeError,ValueError):
        raise VoiceUnavailable("Google audio response invalid", code="voice_response") from None

def direction(lang):
    language="natural native Indian Hindi, Devanagari script" if lang=="hi" else "clear natural English, neutral accent"
    return ("SCENE PROMPT: Intimate, expressive ancient-history documentary storyteller speaking "
            "directly to one curious listener. Speak "+language+". Open with curiosity, build tension "
            "naturally, and land the final revelation with warmth. Use a subtle vocal smile, "
            "authentic emphasis and natural breath; never sound like a newsreader or a sales pitch. "
            "Maintain the same voice and recording perspective. Aim for 145–160 words per minute. "
            "SAMPLE CONTEXT: Imagine you are telling a friend a surprising discovery by a campfire. "
            "Each paragraph is the next visual beat in one continuous story; leave a brief natural "
            "pause at paragraph boundaries, without long dead air. Read only the exact script "
            "below, verbatim, without reading directions or adding words, music or effects.")

def generate_full(lines,lang,*,plain=False):
    model=os.getenv("GOOGLE_TTS_MODEL",MODEL)
    voice=os.getenv(f"GOOGLE_TTS_VOICE_{lang.upper()}",os.getenv("GOOGLE_TTS_VOICE",VOICE))
    script="\n\n".join(lines)
    prompt=script if plain else direction(lang)+"\n\nSCRIPT:\n"+script
    payload={"contents":[{"parts":[{"text":prompt}]}],
             "generationConfig":{"responseModalities":["AUDIO"],
                  "speechConfig":{"voiceConfig":{"prebuiltVoiceConfig":{"voiceName":voice}}}}}
    parts=request(model,payload)
    clips=[]
    for part in parts:
        if part.get("thought"):continue
        inline=part.get("inlineData",{})
        mime=inline.get("mimeType","")
        if not mime.lower().startswith("audio/"):continue
        raw=base64.b64decode(inline["data"],validate=True)
        if mime.lower().startswith(("audio/wav","audio/x-wav")) or raw.startswith(b"RIFF"):
            samples,rate=sf.read(io.BytesIO(raw),dtype="float32")
            if rate!=RATE or samples.ndim!=1:raise VoiceUnavailable("Unexpected WAV format")
        elif mime.lower().startswith(("audio/l16","audio/pcm")):
            match=re.search(r"rate\s*=\s*(\d+)",mime,re.I)
            if match and int(match.group(1))!=RATE:raise VoiceUnavailable("Unexpected PCM rate")
            if len(raw)%2:raise VoiceUnavailable("Incomplete PCM sample")
            samples=np.frombuffer(raw,dtype="<i2").astype(np.float32)/32768
        else:raise VoiceUnavailable("Unsupported audio encoding")
        clips.append(samples)
    if not clips:raise VoiceUnavailable("No audio returned")
    samples=np.concatenate(clips)
    if not len(samples) or not np.isfinite(samples).all() or np.max(np.abs(samples))<.01:
        raise VoiceUnavailable("Full narration signal outside limits", code="voice_signal")
    if not 24<=len(samples)/RATE<=59:
        raise VoiceUnavailable(f"Full narration length {len(samples)/RATE:.1f}s outside 24–59s",
                               code="voice_duration")
    return samples,model,voice

def wav_bytes(samples):
    buffer=io.BytesIO()
    sf.write(buffer,samples,RATE,format="WAV",subtype="PCM_16")
    return buffer.getvalue()

def normalize(s):
    # Preserve Devanagari combining marks. Ignore punctuation, case and spaces.
    return "".join(c for c in unicodedata.normalize("NFKC",s).casefold()
                   if unicodedata.category(c)[0] in "LMN")

def measure(samples,lines):
    # Request actual heard words, not a copy of the expected script. Explicitly
    # reject extra speech, omitted words and unreliable scene boundaries.
    prompt=("Transcribe the attached audio independently, listening to every word. "
        "Then locate each of the following exact script passages in the recording. "
        "Return JSON {transcript:string, scenes:[{id:integer, heard:string, "
        "start:number,end:number}], extra_speech:boolean}. Times are elapsed seconds "
        "from the start of audio, with decimals. Start/end are the first/last spoken "
        "sound of each passage. If a passage is missing or differs, report what was "
        "actually heard. Do not guess times from word counts. Do not copy the expected "
        "transcript into heard unless the recording matches. Script passages: "+
        json.dumps([{"id":i,"text":line} for i,line in enumerate(lines)],ensure_ascii=False))
    model=os.getenv("GOOGLE_ALIGN_MODEL",ALIGN_MODEL)
    parts=request(model,{"contents":[{"parts":[{"text":prompt},{"inlineData":{
        "mimeType":"audio/wav","data":base64.b64encode(wav_bytes(samples)).decode("ascii")}}]}],
        "generationConfig":{"responseMimeType":"application/json","maxOutputTokens":4096,
                            "temperature":0.1}})
    return json.loads("".join(p.get("text","") for p in parts if not p.get("thought")))

def split_aligned(samples,lines,alignment):
    """Snap model-estimated passage boundaries to a local low-energy frame.

    No per-scene time stretching: retain the actual full-story performance.
    Strict transcript match may reject valid number expansions or ASR errors;
    in that case the caller falls back to a single provider for the language.
    """
    total=len(samples)/RATE
    rows=alignment.get("scenes",[])
    if alignment.get("extra_speech") is not False or normalize(alignment.get("transcript",""))!=normalize(" ".join(lines)):
        raise VoiceUnavailable("Narration transcript did not match approved script", code="voice_transcript")
    if not isinstance(rows,list) or len(rows)!=len(lines):raise VoiceUnavailable("Incomplete alignment", code="voice_alignment_shape")
    previous=0
    for i,(row,line) in enumerate(zip(rows,lines)):
        if row.get("id")!=i or normalize(row.get("heard",""))!=normalize(line):
            raise VoiceUnavailable("Scene narration mismatch", code="voice_scene_text")
        start,end=float(row["start"]),float(row["end"])
        if not (math.isfinite(start) and math.isfinite(end) and 0<=start<end<=total+.12 and start>=previous-.12):
            raise VoiceUnavailable("Invalid or overlapping measured scene timing", code="voice_alignment_time")
        previous=end
    if float(rows[0]["start"])>1.0 or total-float(rows[-1]["end"])>1.5:
        raise VoiceUnavailable("Unaccounted leading/trailing audio", code="voice_boundary")
    step=RATE//FPS
    bounds=[0]
    for left,right in zip(rows,rows[1:]):
        mid=(float(left["end"])+float(right["start"]))/2
        # The final cut must be low energy and close to the observed speech gap.
        lo=max(bounds[-1]//step+18,math.ceil((mid-.30)*FPS))
        hi=min((len(samples)-1)//step,math.floor((mid+.30)*FPS))
        if lo>hi:raise VoiceUnavailable("No valid boundary", code="voice_boundary")
        def energy(frame):
            n=frame*step
            part=samples[max(0,n-240):min(len(samples),n+240)]
            return float(np.sqrt(np.mean(part**2))) if len(part) else 1
        frame=min(range(lo,hi+1),key=lambda f:energy(f)+.003*abs(f/FPS-mid))
        if energy(frame)>.035:raise VoiceUnavailable("No quiet scene boundary near alignment", code="voice_boundary")
        bounds.append(frame*step)
    padded=np.pad(samples,(0,(-len(samples))%step))
    bounds.append(len(padded))
    chunks=[padded[a:b] for a,b in zip(bounds,bounds[1:])]
    if any(not .75<=len(c)/RATE<=10 or np.max(np.abs(c))<.005 for c in chunks):
        raise VoiceUnavailable("Scene duration or speech signal invalid", code="voice_scene_duration")
    return chunks,[n/RATE for n in bounds]

def render(beats,lang,out):
    out=Path(out)
    lines=[beat["narration"].strip() for beat in beats]
    if not 6<=len(lines)<=12 or any(not line for line in lines):raise ValueError("Invalid approved script")
    recover=os.getenv("SHORTS_GOOGLE_VOICE_RECOVERY")=="true"
    tts_requests=alignment_requests=1
    try:
        samples,model,voice=generate_full(lines,lang)
    except VoiceUnavailable as error:
        if not recover or error.code not in ("voice_duration","voice_signal","voice_incomplete"):
            raise
        print("Same-voice retry: "+lang+" "+error.code+"; use original plain-script prompt",flush=True)
        tts_requests=2
        samples,model,voice=generate_full(lines,lang,plain=True)

    def align():
        try:
            return split_aligned(samples,lines,measure(samples,lines))
        except (ValueError,KeyError,IndexError,TypeError,AttributeError) as error:
            raise VoiceUnavailable("Malformed narration alignment", code="voice_alignment_shape") from error

    try:
        chunks,bounds=align()
    except VoiceUnavailable as error:
        if not recover or error.code not in (
            "voice_transcript","voice_alignment_shape","voice_scene_text",
            "voice_alignment_time","voice_boundary","voice_scene_duration",
        ):
            raise
        print("Same-audio alignment retry: "+lang+" "+error.code,flush=True)
        alignment_requests=2
        chunks,bounds=align()
    # All validation precedes committing any individual audio file.
    for i,chunk in enumerate(chunks):
        sf.write(out/f"{lang}_{i}.wav",chunk,RATE,subtype="PCM_16")
    full=out/f"narration_{lang}.wav"
    full.write_bytes(wav_bytes(samples))
    report={"provider":"google-gemini-tts","model":model,"voice":voice,
            "language":lang,"tts_requests":tts_requests,"alignment_requests":alignment_requests,
            "timing":"audio-derived scene estimates, snapped to quiet frame boundaries",
            "boundaries_seconds":bounds,
            "script_sha256":hashlib.sha256("\n".join(lines).encode()).hexdigest(),
            "narration_sha256":hashlib.sha256(full.read_bytes()).hexdigest()}
    (out/f"voice_alignment_{lang}.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return [len(c)/RATE for c in chunks],report
