"""Explicitly opted-in, three-request artwork provider for thumbnail A/B/C packs."""
import os
from pathlib import Path
import re
import tempfile

import requests

import image_contracts
from long_thumbnail_experiments import pack


def cloudflare_thumbnail_generator(art_directory, account, token, http=requests):
    if not re.fullmatch(r"[a-fA-F0-9]{32}", account) or not token:
        raise ValueError("Configured Cloudflare image credentials required")
    count = 0
    def generate(prompt, ordinal):
        nonlocal count
        if count >= 3 or count != ordinal:
            raise ValueError("Only three ordered, original artwork requests are allowed")
        count += 1
        payload = image_contracts.schnell_payload(prompt, 4)
        url = ("https://api.cloudflare.com/client/v4/accounts/" + account
               + "/ai/run/@cf/black-forest-labs/flux-1-schnell")
        with http.post(
            url, json=payload, headers={"Authorization": "Bearer " + token},
            timeout=(10, 75), allow_redirects=False, stream=True,
        ) as response:
            if response.status_code != 200:
                raise RuntimeError(f"Artwork request {ordinal+1} returned HTTP {response.status_code}; no retry")
            buf=bytearray()
            for chunk in response.iter_content(chunk_size=65536):
                buf.extend(chunk)
                if len(buf) > 12_000_000:
                    raise ValueError("Provider image response exceeded size cap")
            class Result:
                headers=response.headers
                content=bytes(buf)
                def json(self):
                    import json
                    return json.loads(self.content)
            raw, _ = image_contracts.decode_image(Result(), min_edge=512)
        p=art_directory / f"art-{ordinal}.img"
        p.write_bytes(raw)
        return p
    return generate


def generate_pack(spec, destination, ledger):
    if os.environ.get("OPT_IN_THUMBNAIL_MODEL_REQUESTS") != "true":
        raise RuntimeError("Model call is opt-in; choose the dedicated generate run")
    with tempfile.TemporaryDirectory() as t:
        generator=cloudflare_thumbnail_generator(Path(t), os.environ.get("CLOUDFLARE_ACCOUNT_ID",""),
                                                  os.environ.get("CLOUDFLARE_API_TOKEN",""))
        return pack(spec, destination, ledger, generator=generator)
