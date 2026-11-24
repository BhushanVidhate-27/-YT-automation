"""Read-only provider diagnostics. Never log credentials or raw API responses."""
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

import requests


def probe(url, token):
    try:
        response = requests.get(url, headers={"Authorization": "Bearer " + token},
                                timeout=25, allow_redirects=False)
        result = {"http_status": response.status_code}
        if response.ok:
            try:
                return result, response.json()
            except ValueError:
                result["error"] = "non_json_response"
        return result, {}
    except requests.RequestException as error:
        return {"error": type(error).__name__}, {}


def main():
    names = ("MODEL_BASE_URL", "MODEL_API_KEY", "MODEL_NAME", "CLOUDFLARE_ACCOUNT_ID",
             "CLOUDFLARE_API_TOKEN", "KAGGLE_API_TOKEN", "KAGGLE_NOTEBOOK_OWNER",
             "ZERNIO_API_KEY", "ZERNIO_YOUTUBE_ACCOUNT_ID", "GOOGLE_DRIVE_REFRESH_TOKEN",
             "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_DRIVE_FOLDER_ID")
    report = {"configured": {key: bool(os.getenv(key)) for key in names}}
    base = os.getenv("MODEL_BASE_URL", "").rstrip("/")
    if base and os.getenv("MODEL_API_KEY"):
        status, body = probe(base + "/models", os.environ["MODEL_API_KEY"])
        models = [x.get("id", "") for x in body.get("data", []) if isinstance(x, dict)]
        status.update(host=urlsplit(base).hostname, model_count=len(models),
                      video_candidates=[x for x in models if re.search(
                          r"wan|veo|kling|seedance|ltx|video|sora|hunyuan", x, re.I)][:40])
        report["text_provider"] = status
    if os.getenv("CLOUDFLARE_API_TOKEN") and os.getenv("CLOUDFLARE_ACCOUNT_ID"):
        url = ("https://api.cloudflare.com/client/v4/accounts/" +
               os.environ["CLOUDFLARE_ACCOUNT_ID"] + "/ai/models/search?per_page=100")
        status, body = probe(url, os.environ["CLOUDFLARE_API_TOKEN"])
        entries = body.get("result", [])
        status["video_candidates"] = [x.get("name", "") for x in entries
            if isinstance(x, dict) and re.search(r"wan|veo|kling|seedance|ltx|video",
                                                x.get("name", ""), re.I)]
        status["success"] = body.get("success", False)
        report["cloudflare"] = status
    if os.getenv("ZERNIO_API_KEY"):
        status, body = probe("https://zernio.com/api/v1/accounts", os.environ["ZERNIO_API_KEY"])
        accounts = body.get("accounts", [])
        status["configured_account_found"] = any(
            x.get("_id", x.get("id")) == os.getenv("ZERNIO_YOUTUBE_ACCOUNT_ID")
            for x in accounts if isinstance(x, dict))
        report["zernio"] = status
    Path("output").mkdir(exist_ok=True)
    Path("output/provider_preflight.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
