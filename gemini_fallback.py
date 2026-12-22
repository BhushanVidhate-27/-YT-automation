"""Independent Google Gemini backup for structured cartoon scripts.

Uses Google AI Studio GEMINI_API_KEY, not the YouTube/Drive OAuth client.
Pure stdlib REST; avoids changing the production Python environment.
"""
import json
import base64
import os
import re
import time
import urllib.error
import urllib.request

API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_MODEL = "gemini-3.5-flash-lite"


class ProviderUnavailable(RuntimeError):
    """An authentication/quota/network blocker, not a story-schema retry."""



def parse_json_object(value):
    if not isinstance(value, str):
        raise ValueError("Gemini text is missing")
    decoder = json.JSONDecoder()
    for match in re.finditer(r"[{]", value):
        try:
            obj, _ = decoder.raw_decode(value[match.start():])
        except ValueError:
            continue
        if isinstance(obj, dict):
            return obj
    raise ValueError("Gemini returned no complete JSON object")


def gemini_configured():
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def generate_json(system, prompt, max_output_tokens=8192, *, reference_images=(), transport=None, response_schema=None):
    if os.getenv("MANUAL_FULL_PIPELINE") != "true" or transport is not None:
        return _generate_json(system, prompt, max_output_tokens, reference_images=reference_images, transport=transport, response_schema=response_schema)
    for attempt in range(2):
        try:
            return _generate_json(system, prompt, max_output_tokens, reference_images=reference_images,response_schema=response_schema)
        except ProviderUnavailable as exc:
            unattended=os.getenv("SHORTS_UNATTENDED") == "true"
            if unattended and re.search(r"\bHTTP 429\b",str(exc)):
                from production_policy import RetryLater
                raise RetryLater("Gemini quota reached") from exc
            temporary=bool(re.search(r"HTTP (429|500|502|503|504|524)|connection failed",str(exc)))
            if not temporary:raise
            if attempt==1:
                if unattended:
                    from production_policy import TransientShortsError
                    raise TransientShortsError("Gemini transient failure after provider retry") from exc
                print("RETRY_LATER: Gemini temporarily unavailable",flush=True)
                raise
            wait=5
            print("Gemini transient error; retry in", wait, "seconds", flush=True)
            time.sleep(wait)


def _generate_json(system, prompt, max_output_tokens=8192, *, reference_images=(), transport=None, response_schema=None):
    """Make one actual Gemini Developer API request and return validated JSON.

    The caller still validates required cartoon fields; no fallback silently
    invents a script. Never logs the key or response body containing user data.
    """
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise ProviderUnavailable(
            "Google Gemini backup unavailable: add GEMINI_API_KEY in GitHub Actions Secrets "
            "(create a Gemini API key at https://aistudio.google.com/apikey)"
        )
    model = os.getenv("GEMINI_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    if not re.fullmatch(r"gemini-[a-zA-Z0-9.-]{2,72}", model):
        raise ValueError("Invalid GEMINI_MODEL setting")
    if not 256 <= max_output_tokens <= 32768:
        raise ValueError("Invalid Gemini output token limit")
    parts = [{"text": str(prompt)}]
    for asset in reference_images:
        if isinstance(asset, dict):
            mime, raw = asset["mime_type"], asset["data"]
        else:
            mime, raw = asset
        if mime not in ("image/png", "image/jpeg", "image/webp", "application/pdf"):
            raise ValueError("Unsupported model reference asset MIME type")
        if not isinstance(raw, bytes) or len(raw) > 5_000_000:
            raise ValueError("Reference image must contain at most 5 MB of bytes")
        parts.append({"inlineData": {"mimeType": mime,
                                      "data": base64.b64encode(raw).decode("ascii")}})
    payload = {
        "systemInstruction": {"parts": [{"text": str(system) + " Respond with one complete JSON object only."}]},
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {
            "temperature": 0.6,
            "maxOutputTokens": max_output_tokens,
            "responseMimeType": "application/json",
        },
    }
    if response_schema is not None:
        payload["generationConfig"]["responseJsonSchema"]=response_schema
    request = urllib.request.Request(
        API_ROOT + "/" + model + ":generateContent",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
        method="POST",
    )
    try:
        opener = transport or urllib.request.urlopen
        with opener(request, timeout=110) as response:
            result = json.load(response)
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            body = json.loads(exc.read(4096).decode("utf-8"))
            error = body.get("error", {})
            detail = str(error.get("status", "")).strip()
        except (ValueError, UnicodeError, AttributeError):
            pass
        raise ProviderUnavailable(
            f"Google Gemini API HTTP {exc.code}" + (f" ({detail})" if detail else "") +
            "; check the AI Studio API key, model availability, quota and billing settings"
        ) from exc
    except urllib.error.URLError as exc:
        raise ProviderUnavailable("Google Gemini API connection failed") from exc
    candidates = result.get("candidates", [])
    if not candidates:
        reason = result.get("promptFeedback", {}).get("blockReason", "no candidates")
        raise ValueError("Google Gemini returned no generated content: " + str(reason)[:60])
    candidate = candidates[0]
    if candidate.get("finishReason") not in ("STOP", None):
        raise ValueError("Google Gemini generation incomplete: " + str(candidate.get("finishReason")))
    chunks = candidate.get("content", {}).get("parts", [])
    raw = "".join(str(part.get("text", "")) for part in chunks if isinstance(part, dict))
    obj = json.loads(raw) if response_schema is not None else parse_json_object(raw)
    if not isinstance(obj,dict):raise ValueError("Expected JSON object")
    print("Google Gemini JSON backup accepted:", model, flush=True)
    return obj
