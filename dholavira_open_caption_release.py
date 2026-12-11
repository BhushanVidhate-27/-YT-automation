"""Public delivery of the reviewed, open-caption Dholavira derivatives only."""
import json
import os
from pathlib import Path

from googleapiclient.http import MediaFileUpload
import captioning
import dholavira_reviewed_release as locked
from dholavira_open_captions import digest
import production_standards as standards
import shorts_upload
import youtube_packaging as package
import youtube_uploader as upload


def main():
    if os.getenv("OPEN_CAPTION_REVIEW")!="dholavira-dec11-verified-captions":
        raise ValueError("Exact caption-derivative review required")
    lang=os.environ["LANGUAGE"]
    media=Path("caption-input")
    prior=Path("release-input")
    video=locked.one(media,f"dholavira_open_captions_{lang}.mp4")
    source=locked.one(prior,f"documentary_{lang}.mp4")
    report=json.loads(locked.one(media,"derivative.json").read_text())[lang]
    if (digest(video)!=os.environ["APPROVED_DERIVATIVE_SHA256"]
            or report["derivative_sha256"]!=os.environ["APPROVED_DERIVATIVE_SHA256"]
            or report["source_sha256"]!=locked.BYTES[lang] or digest(source)!=locked.BYTES[lang]):
        raise ValueError("Final open-caption cut did not match the exact review")
    srt=locked.one(prior,f"captions_{lang}.srt")
    if digest(srt)!=report["captions_sha256"]:
        raise ValueError("Open captions differed from the reviewed text and timing")
    facts=json.loads(locked.one(prior,"dholavira_full_review.json").read_text())
    if (facts["publishing_enabled"] or facts["editorial_status"]!="PENDING_FINAL_REVIEW"
            or facts["visual_source"].get("original_editorial_schematics")!=9
            or not facts["visual_source"].get("passes_source_mix_gate")):
        raise ValueError("Existing source and review gate not satisfied")
    shots=json.loads(locked.one(prior,f"shot_plan_{lang}.json").read_text())["shots"]
    duration=float(shots[-1]["end_seconds"])
    standards.validate_video(video,duration,standards.policy(),require_mastered=True)
    captioning.validate_srt(srt,duration)
    lengths=[sum(float(s["duration_seconds"]) for s in shots if s["source_scene"]==i) for i in range(9)]
    credits=json.loads(locked.one(prior,"media_credits.json").read_text())
    marker=f"YT-AUTO-EPISODE:{locked.PRODUCTION}:{lang}"
    title=locked.TITLE[lang]
    meta=package.safe_metadata(locked.TITLE["en"],lang,package.chapters_from_durations(lengths),marker,credits)
    meta["title"]=title
    thumb=Path(f"dholavira-thumbnail-{lang}.jpg")
    package.render_thumbnail(locked.one(prior,"dholavira-original-schematic-01.png"),thumb,locked.TITLE["en"],0,lang)
    if os.getenv("ENABLE_CAPTION_UPLOAD","false")!="false":
        raise ValueError("This path uses verified open captions, not the caption upload scope")
    api=upload.youtube_client()
    playlist=locked.verify_channel(api,lang)
    present=locked.channel_match(api,playlist,marker)
    if present:
        if present["status"].get("privacyStatus")!="public":
            raise RuntimeError("Existing non-public video requires reconciliation; will not reupload")
        vid=present["id"]
    else:
        vid=upload.upload_private(api,video,title,meta["description"],metadata=meta,privacy="public")
        print("UPLOAD_CHECKPOINT",lang,vid,flush=True)
    shorts_upload.wait_processed(api,vid)
    locked.readback(api,vid,lang,marker,"public")
    print("VERIFIED_PUBLIC",lang,f"https://www.youtube.com/watch?v={vid}",flush=True)
    # Use the established thumbnail scope. A public receipt above remains
    # authoritative if separate thumbnail customization is disabled by YouTube.
    accepted=api.thumbnails().set(videoId=vid,media_body=MediaFileUpload(str(thumb),mimetype="image/jpeg")).execute()
    if not accepted.get("items"):
        raise RuntimeError("YouTube did not accept the thumbnail")
    print("VERIFIED_THUMBNAIL",lang,vid,flush=True)


if __name__=="__main__":
    main()
