"""Supadata-only native timestamped captions for Shorts reference research."""
import os
from shorts_transcripts import hosted,diagnose

def reference(video):
    if not os.getenv("SUPADATA_API_KEY"):
        return None,[{"provider":"supadata","category":"hosted_key_missing"}]
    try:
        rows=hosted(video["id"])
        return {"transcript":rows,"provider":"supadata","evidence_type":"native_captions_no_visual_analysis"},[]
    except Exception as exc:
        return None,[{"provider":"supadata","category":diagnose(exc),"error":type(exc).__name__}]
