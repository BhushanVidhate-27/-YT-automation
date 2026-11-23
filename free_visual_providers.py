"""Free-first licensed visual sourcing: Commons, Pexels, Pixabay.

Optional API keys for stock providers. No scraping, no paid API assumption.
Downloaded media is used only for generic scenery/objects, never assumed to
be historical evidence. Original attribution/source metadata is preserved.
"""
import json
import os
import re
import html
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

import requests
from PIL import Image
import production_standards as standards

HEADERS={"User-Agent":"OpenHistoryDocumentary/1.0 (noncommercial prototype; source attribution preserved)"}
MAX_BYTES=18*1024*1024
ALLOWED_LICENSES={"CC0","Public domain","CC BY 4.0","CC BY-SA 4.0"}


def safe_query(topic):
    words=re.findall(r"[a-zA-Z0-9]+",topic)
    return " ".join(words[:8])[:90]


def commons_search(query):
    """Wikimedia returns actual license/artist metadata, not blanket free claims."""
    result=requests.get("https://commons.wikimedia.org/w/api.php",
        params={"action":"query","generator":"search","gsrsearch":query,
            "gsrnamespace":6,"gsrlimit":12,"prop":"imageinfo",
            "iiprop":"url|extmetadata","iiurlwidth":1280,"format":"json"},
        headers=HEADERS,timeout=25)
    result.raise_for_status()
    media=[]
    for page in result.json().get("query",{}).get("pages",{}).values():
        info=(page.get("imageinfo") or [{}])[0]
        metadata=info.get("extmetadata",{})
        license_name=metadata.get("LicenseShortName",{}).get("value","")
        if license_name not in ALLOWED_LICENSES:
            continue
        url=info.get("thumburl") or info.get("url","")
        if not urlparse(url).hostname or not urlparse(url).hostname.endswith("wikimedia.org"):
            continue
        if not urlparse(url).path.lower().endswith((".jpg",".jpeg",".png")):
            continue
        artist=metadata.get("Artist",{}).get("value","")
        artist=html.unescape(re.sub("<[^>]+>"," ",str(artist)))
        artist=" ".join(artist.split())[:180]
        media.append({"provider":"wikimedia","url":url,
            "source_url":info.get("descriptionurl",url),
            "credit":artist or page.get("title",""),
            "license":license_name})
    return media


def pexels_search(query):
    key=os.getenv("PEXELS_API_KEY")
    if not key:return []
    result=requests.get("https://api.pexels.com/v1/search",
        headers={"Authorization":key},params={"query":query,"per_page":8,
                                              "orientation":"landscape"},timeout=25)
    result.raise_for_status()
    media=[]
    for photo in result.json().get("photos",[]):
        url=photo.get("src",{}).get("large2x") or photo.get("src",{}).get("large")
        if not url:continue
        media.append({"provider":"pexels","url":url,
            "source_url":photo.get("url",""),
            "credit":photo.get("photographer","Pexels contributor"),
            "license":"Pexels License; review restrictions"})
    return media


def pixabay_search(query):
    key=os.getenv("PIXABAY_API_KEY")
    if not key:return []
    result=requests.get("https://pixabay.com/api/",
        params={"key":key,"q":query,"image_type":"photo","orientation":"horizontal",
                "per_page":10,"safesearch":"true"},timeout=25)
    result.raise_for_status()
    media=[]
    for hit in result.json().get("hits",[]):
        url=hit.get("largeImageURL") or hit.get("webformatURL")
        if not url:continue
        media.append({"provider":"pixabay","url":url,
            "source_url":hit.get("pageURL",""),
            "credit":hit.get("user","Pixabay contributor"),
            "license":"Pixabay Content License; review restrictions"})
    return media


def fetch_image(item,destination):
    """Download only validated provider HTTPS URLs, bounded in memory."""
    hostname=(urlparse(item.get("url","")).hostname or "").lower()
    domains={"wikimedia":("wikimedia.org",),
             "pexels":("pexels.com","pexels.photos"),
             "pixabay":("pixabay.com","pixabayusercontent.com")}
    suffixes=domains.get(item.get("provider"),())
    if not item.get("url","").startswith("https://") or not any(
            hostname==domain or hostname.endswith("."+domain) for domain in suffixes):
        raise ValueError("Untrusted image hostname")
    reply=requests.get(item["url"],headers=HEADERS,timeout=35,stream=True)
    reply.raise_for_status()
    if not reply.headers.get("Content-Type","").lower().startswith("image/"):
        raise ValueError("Downloaded media was not an image")
    raw=BytesIO()
    for chunk in reply.iter_content(65536):
        raw.write(chunk)
        if raw.tell()>MAX_BYTES:raise ValueError("Image exceeds download size limit")
    with Image.open(BytesIO(raw.getvalue())) as pic:
        if min(pic.size)<256:raise ValueError("Downloaded image too small")
        Path(destination).parent.mkdir(parents=True,exist_ok=True)
        pic.convert("RGB").save(destination,quality=90)
    standards.validate_source_image(destination)
    return Path(destination)


def source_image(topic,index,destination,seen=None):
    """Try historical Commons first; optional stock for non-specific scenery."""
    query=safe_query(topic)
    providers=[commons_search]
    if os.getenv("ENABLE_STOCK_MEDIA","false").lower()=="true":
        providers.extend([pexels_search,pixabay_search])
    seen=seen if seen is not None else set()
    for search in providers:
        try:
            for item in search(query):
                if item.get("source_url") in seen:continue
                try:
                    path=fetch_image(item,destination)
                    seen.add(item.get("source_url"))
                    return path,item
                except (requests.RequestException,OSError,ValueError) as error:
                    print("Media candidate rejected",item["provider"],type(error).__name__,flush=True)
        except (requests.RequestException,KeyError,ValueError) as error:
            print("Media provider unavailable",search.__name__,type(error).__name__,flush=True)
    return None,None
