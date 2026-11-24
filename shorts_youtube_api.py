"""Official YouTube Data API discovery; metadata is not a transcript."""
import os
import re

def client():
    from googleapiclient.discovery import build
    key=os.getenv("YOUTUBE_API_KEY")
    if key:
        return build("youtube","v3",developerKey=key,cache_discovery=False)
    from google.oauth2.credentials import Credentials
    creds=Credentials(token=None,refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"],client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube.readonly"])
    return build("youtube","v3",credentials=creds,cache_discovery=False)

def seconds(value):
    m=re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?",value)
    if not m: return None
    h,minute,s=(int(x or 0) for x in m.groups())
    return 3600*h+60*minute+s

def discover(youtube,channel,limit=5):
    handle=channel["url"].rstrip("/").split("/")[-1]
    response=youtube.channels().list(part="contentDetails",forHandle=handle).execute()
    if not response.get("items"): raise ValueError("Channel handle not found")
    uploads=response["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    items=youtube.playlistItems().list(part="contentDetails",playlistId=uploads,maxResults=50).execute().get("items",[])
    ids=[x["contentDetails"]["videoId"] for x in items]
    if not ids: return []
    videos=youtube.videos().list(part="snippet,contentDetails,statistics",id=",".join(ids)).execute().get("items",[])
    results=[]
    for v in videos:
        length=seconds(v["contentDetails"]["duration"])
        if length is None or not 1<=length<=180: continue
        sn=v["snippet"]
        if sn.get("liveBroadcastContent","none")!="none": continue
        results.append({"id":v["id"],"title":sn["title"],"description":sn.get("description",""),"published":sn.get("publishedAt"),"seconds":length,"views":int(v.get("statistics",{}).get("viewCount",0)),"caption_available":v["contentDetails"].get("caption")=="true","source":"youtube-data-api-v3","format":"short_candidate_unverified"})
    return sorted(results,key=lambda v:v["views"],reverse=True)[:limit]
