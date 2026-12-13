"""One-off, no-provider preview using only the saved approved scene assets."""
import hashlib
import json
from pathlib import Path
import wave

import shorts_bilingual as b
from captioning import save_srt, validate_srt
from reference_video import ken_burns, sha
from shorts_caption_styles import write_styled_captions

CACHE = Path("short_output")
OUTPUT = Path("rough_preview")
ORIGINAL = "49057219477"
EXCLUDE = 1  # zero-based: the second scene failed its action check


def read(name):
    return json.loads((CACHE / name).read_text(encoding="utf-8"))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    if read("stage_identity.json").get("run_id") != ORIGINAL:
        raise ValueError("Wrong original preview cache")
    proof = read("scene_cache.json")
    story = read("scene_prompts.json")
    identity = proof["identity"]
    if (identity["plan_sha256"] != sha(story)
            or identity["anchor_sha256"] != digest(CACHE/"character_anchor.png")):
        raise ValueError("Approved frames do not belong to this storyboard")
    script = read("script_en.json")
    timeline = read("timeline_en.json")
    if len(story["shots"]) != 8 or len(script["beats"]) != 8 or len(timeline) != 8:
        raise ValueError("Unexpected scene count")
    accepted = proof["accepted"]
    keep = [i for i in range(8) if i != EXCLUDE]
    if set(accepted) != {str(i) for i in keep}:
        raise ValueError("Original approval does not cover exactly the seven remaining scenes")
    if len(proof.get("minor_visual", {})) > 1:
        raise ValueError("Saved scenes exceeded the existing minor-variation limit")
    checked_voice=read("stage_checkpoints.json")["voice-en"]
    if (checked_voice["status"]!="complete" or checked_voice["run_id"]!=ORIGINAL
            or checked_voice["files"].get(str(CACHE/"timeline_en.json"))!=digest(CACHE/"timeline_en.json")):
        raise ValueError("No verified original English narration checkpoint")
    OUTPUT.mkdir(exist_ok=True)
    audio = OUTPUT/"narration.wav"
    lines, durations, clips = [], [], []
    with wave.open(str(audio),"wb") as merged:
        for i in keep:
            shot = story["shots"][i]
            narration = script["beats"][i]["narration"]
            if shot["scene_id"] != i or shot["narration"] != narration:
                raise ValueError("Narration no longer matches the approved scene")
            image = CACHE/f"scene_{i:03d}.jpg"
            voice = CACHE/f"en_{i}.wav"
            if digest(image) != accepted[str(i)]:
                raise ValueError("Reviewed image changed")
            if checked_voice["files"].get(str(voice)) != digest(voice):
                raise ValueError("Approved narration changed")
            frames = round(timeline[i]*24)
            seconds = frames/24
            with wave.open(str(voice),"rb") as wav:
                if wav.getnchannels()!=1 or wav.getsampwidth()!=2 or wav.getframerate()!=24000:
                    raise ValueError("Unexpected original voice format")
                if abs(wav.getnframes()/24000-seconds)>.10:
                    raise ValueError("Original audio duration does not match its timeline")
                if not clips:
                    merged.setparams(wav.getparams())
                merged.writeframes(wav.readframes(wav.getnframes()))
            moving = OUTPUT/f"motion_{i}.mp4"
            edited = OUTPUT/f"clip_{i}.mp4"
            ken_burns(image,moving,seconds+.15,orientation="portrait",direction=1 if i%2==0 else -1)
            b.run("ffmpeg","-v","error","-y","-i",str(moving),"-frames:v",str(frames),
                  "-vf","scale=720:1280,fps=24,setsar=1,format=yuv420p",
                  "-an","-c:v","libx264","-preset","fast",str(edited))
            clips.append(edited)
            durations.append(seconds)
            lines.append(narration)
    subtitle=OUTPUT/"captions.srt"
    save_srt(lines,durations,subtitle)
    validate_srt(subtitle,sum(durations))
    styled=OUTPUT/"captions.ass"
    write_styled_captions(subtitle,styled,lang="en",title=script.get("title",""))
    concat=OUTPUT/"concat.txt"
    concat.write_text("\n".join(f"file '{clip.name}'" for clip in clips)+"\n",encoding="utf-8")
    final=OUTPUT/"English-rough-preview.mp4"
    b.encode_short_delivery(concat,audio,subtitle,final,styled_captions=styled)
    b.run("ffmpeg","-v","error","-xerror","-i",str(final),"-f","null","-")
    if abs(b.duration(final)-sum(durations))>.25:
        raise ValueError("Preview audio/video duration mismatch")
    print("Rough preview only: seven verified scenes, one scene and its voice/caption removed")


if __name__=="__main__":
    main()
