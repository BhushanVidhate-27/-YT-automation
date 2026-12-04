"""Fetch only explicitly registered public Shorts on one verified owned channel."""
import argparse
from datetime import datetime, timedelta
import json
import os
import re
from shorts_learning import METRICS, PT, LAG, bounds, evaluate


def clients():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build

    scopes = ["https://www.googleapis.com/auth/yt-analytics.readonly",
              "https://www.googleapis.com/auth/youtube.readonly"]
    creds = Credentials(token=None, refresh_token=os.environ["YT_EXPERIMENT_REFRESH_TOKEN"],
                        token_uri="https://oauth2.googleapis.com/token",
                        client_id=os.environ["YT_EXPERIMENT_CLIENT_ID"],
                        client_secret=os.environ["YT_EXPERIMENT_CLIENT_SECRET"],
                        scopes=scopes)
    return (build("youtube", "v3", credentials=creds, cache_discovery=False),
            build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False))


def duration(text):
    m = re.fullmatch(r"PT(?:(\d+)M)?(?:(\d+)S)?", text)
    if not m:
        return None
    return 60 * int(m[1] or 0) + int(m[2] or 0)


def extract_one(report):
    headers = [x.get("name") for x in report.get("columnHeaders", [])]
    rows = report.get("rows", [])
    if len(rows) != 1 or headers != list(METRICS) or len(rows[0]) != len(METRICS):
        return None
    return dict(zip(METRICS, rows[0]))


def collect(registry, yt, analytics, today):
    evaluate(registry, {}, today)  # validate all scope and IDs before network calls
    mine = yt.channels().list(part="id", mine=True, maxResults=50).execute().get("items", [])
    if [v["id"] for v in mine] != [registry["channel"]]:
        raise ValueError("read token channel does not exactly match experiment registry")
    videos = registry["videos"]
    if not videos:
        return {}
    out = {}
    for offset in range(0, len(videos), 50):
        batch = videos[offset:offset+50]
        got = yt.videos().list(part="snippet,status,contentDetails", id=",".join(x["id"] for x in batch)).execute()
        actual = {x["id"]: x for x in got.get("items", [])}
        for v in batch:
            m = actual.get(v["id"])
            if (not m or m["snippet"]["channelId"] != registry["channel"]
                    or m["status"]["privacyStatus"] != "public"
                    or m["snippet"]["publishedAt"] != v["published_at"]
                    or duration(m["contentDetails"]["duration"]) != v["seconds"]):
                continue
            first, last = bounds(v["published_at"])
            if today < last + timedelta(days=LAG):
                continue
            result = analytics.reports().query(
                ids="channel==MINE", startDate=first.isoformat(), endDate=last.isoformat(),
                filters="video==" + v["id"],
                metrics=",".join(METRICS)
            ).execute()
            metrics = extract_one(result)
            if metrics is not None:
                out[v["id"]] = {"from":first.isoformat(), "to":last.isoformat(),
                                "complete":True, "metrics":metrics}
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registry")
    opts = parser.parse_args()
    with open(opts.registry, encoding="utf-8") as h:
        registry = json.load(h)
    current = datetime.now(PT).date()
    try:
        yt, analytics = clients()
        report = evaluate(registry, collect(registry, yt, analytics, current), current)
    except Exception as exc:
        status = getattr(getattr(exc, "resp", None), "status", None)
        raise SystemExit("Experiment analytics unavailable; no decision or action. "
                         f"Error type: {type(exc).__name__}; HTTP: {status or 'none'}") from None
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
