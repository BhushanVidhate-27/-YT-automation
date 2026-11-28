"""Shorts-only JSON adapter; reuse the existing WusRouter configuration."""
import json
import os
import re
import time

def decode(raw):
    raw=raw.strip()
    if raw.startswith("```"):
        raw=re.sub(r"^```(?:json)?\s*|\s*```$","",raw,flags=re.I)
    data=json.loads(raw)
    if not isinstance(data,dict):
        raise ValueError("Expected JSON object")
    return data

def primary(prompt):
    import requests
    from urllib.parse import urlparse
    base=os.getenv("MODEL_BASE_URL","").rstrip("/")
    key=os.getenv("MODEL_API_KEY","")
    model=os.getenv("MODEL_NAME","")
    if urlparse(base).scheme!="https" or not key or not model:
        raise RuntimeError("Missing or invalid WusRouter settings")
    for attempt in range(2):
        print("WusRouter text request",attempt+1,flush=True)
        try:
            response=requests.post(base+"/chat/completions",headers={"Authorization":"Bearer "+key},
                json={"model":model,"messages":[{"role":"user","content":"Return a single JSON object. "+prompt}],"response_format":{"type":"json_object"}},timeout=(10,65))
            response.raise_for_status()
            choice=response.json()["choices"][0]
            if choice.get("finish_reason")=="length":
                raise ValueError("Truncated response")
            return decode(choice["message"]["content"])
        except (requests.RequestException,ValueError,KeyError,IndexError,TypeError) as exc:
            status=getattr(getattr(exc,"response",None),"status_code",None)
            print("WusRouter attempt failed:",type(exc).__name__,"status",status,flush=True)
            if attempt==1 or status in (400,401,403,404): break
            time.sleep(2)
    raise RuntimeError("WusRouter text generation failed") from None

def fallback(prompt):
    from google import genai
    from google.genai import types
    from shorts_gemini_reference import generate_json as gemini
    if not os.getenv("GEMINI_API_KEY"):
        raise RuntimeError("Gemini fallback key missing")
    for attempt in range(2):
        print("Gemini text fallback request",attempt+1,flush=True)
        try:
            client=genai.Client(api_key=os.environ["GEMINI_API_KEY"],vertexai=False,
                http_options=types.HttpOptions(timeout=60000))
            return gemini(prompt,client=client)
        except Exception as exc:
            print("Gemini attempt failed:",type(exc).__name__,getattr(exc,"category",""),flush=True)
            if attempt==1 and getattr(exc,"category","") in ("gemini_quota","gemini_request_failed"):
                print("RETRY_LATER: Gemini temporary text API failure",flush=True)
            if attempt==0: time.sleep(2)
    raise RuntimeError("Gemini fallback failed") from None

def generate_json(prompt):
    try:
        return primary(prompt)
    except RuntimeError:
        return fallback(prompt)
