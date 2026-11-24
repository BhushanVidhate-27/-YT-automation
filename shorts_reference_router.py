"""Supadata first; Gemini video analysis only when configured to allow it."""
import os
from shorts_transcripts import hosted,diagnose

def reference(video,analyze):
    mode=os.getenv("SHORTS_REFERENCE_PROVIDER","supadata").lower()
    if mode not in ("supadata","gemini","auto"):
        raise ValueError("Unknown Shorts reference provider")
    errors=[]
    if mode in ("supadata","auto"):
        try:
            if not os.getenv("SUPADATA_API_KEY"):
                errors.append({"provider":"supadata","category":"hosted_key_missing"})
            else:
                rows=hosted(video["id"])
                return {"transcript":rows,"provider":"supadata","evidence_type":"native_captions_no_visual_analysis"},errors
        except Exception as exc:
            errors.append({"provider":"supadata","category":diagnose(exc),"error":type(exc).__name__})
        if mode=="supadata":return None,errors
    try:
        result=analyze(video["id"],video["seconds"])
        return {"analysis":result,"provider":"gemini"},errors
    except Exception as exc:
        errors.append({"provider":"gemini","category":getattr(exc,"category","invalid_gemini_analysis"),"error":type(exc).__name__})
    return None,errors
