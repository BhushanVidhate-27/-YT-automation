"""Zernio transport for private YouTube video uploads."""
import os
import re
from urllib.parse import urlsplit

import requests

API = "https://zernio.com/api/v1"


class ZernioUploader:
    def __init__(self):
        self.key = os.environ.get("ZERNIO_API_KEY", "").strip()
        self.account = os.environ.get("ZERNIO_YOUTUBE_ACCOUNT_ID", "").strip()
        if not self.key or not re.fullmatch(r"[a-fA-F0-9]{24}", self.account):
            raise ValueError("Zernio needs an API key and a connected YouTube account ID")

    def request(self, method, path, payload=None, key=None):
        headers = {"Authorization": f"Bearer {self.key}"}
        if key:
            headers["Idempotency-Key"] = key
        try:
            response = requests.request(method, API + path, json=payload, headers=headers,
                                        timeout=(10, 240), allow_redirects=False)
        except requests.RequestException as error:
            raise RuntimeError(f"Zernio request failed: {type(error).__name__}") from None
        if not 200 <= response.status_code < 300:
            raise RuntimeError(f"Zernio {method} returned HTTP {response.status_code}")
        return response.json()

    def upload_media(self, path, content_type):
        data = self.request("POST", "/media/presign", {
            "filename": path.name, "contentType": content_type, "size": path.stat().st_size,
        })
        upload_url, public_url = data.get("uploadUrl", ""), data.get("publicUrl", "")
        for url in (upload_url, public_url):
            parsed = urlsplit(url)
            if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
                raise RuntimeError("Zernio returned an invalid HTTPS media URL")
        try:
            with path.open("rb") as stream:
                response = requests.put(upload_url, data=stream, headers={"Content-Type": content_type},
                                        timeout=(10, 300), allow_redirects=False)
        except requests.RequestException as error:
            raise RuntimeError(f"Zernio media upload failed: {type(error).__name__}") from None
        if not 200 <= response.status_code < 300:
            raise RuntimeError(f"Zernio media storage returned HTTP {response.status_code}")
        return public_url

    def submit(self, video_url, thumbnail_url, title, description, tags, key):
        media = {"type": "video", "url": video_url}
        if thumbnail_url:
            media["thumbnail"] = thumbnail_url
        result = self.request("POST", "/posts", {
            "content": description, "tags": tags, "mediaItems": [media],
            "platforms": [{
                "platform": "youtube", "accountId": self.account,
                "platformSpecificData": {
                    "title": title[:100], "visibility": "private", "categoryId": "27",
                    "madeForKids": False, "containsSyntheticMedia": True,
                },
            }],
            "publishNow": True,
        }, key=key)
        return result.get("post", {"_id": result.get("postId")})

    def get_post(self, post_id):
        if not re.fullmatch(r"[a-fA-F0-9]{24}", post_id):
            raise ValueError("Invalid Zernio post ID")
        return self.request("GET", "/posts/" + post_id)["post"]

    def youtube_id(self, post):
        for target in post.get("platforms", []):
            account = target.get("accountId")
            if isinstance(account, dict):
                account = account.get("_id")
            if target.get("platform") == "youtube" and account == self.account:
                video_id = target.get("platformPostId")
                if target.get("status") == "published" and re.fullmatch(r"[\w-]{11}", video_id or ""):
                    return video_id
                if target.get("status") == "failed":
                    raise RuntimeError("Zernio reported a failed YouTube post; inspect the saved post")
        return None
