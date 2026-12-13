"""Preview only: join original approved assets and one unreviewed scene candidate."""
import hashlib
import io
import json
from pathlib import Path
import wave

from PIL import Image, ImageOps
import shorts_bilingual as b
from captioning import save_srt, validate_srt
from reference_video import ken_burns, sha, cloudflare_reference_image, check_image, compact_image, repair_feedback
from shorts_caption_styles import write_styled_captions

CACHE = Path("short_output")
OUTPUT = Path("full_preview")
ORIGINAL = "49057219477"
RESTORE = 1  # zero-based second scene; original rejection was not saved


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
    keep = list(range(8))
    if set(accepted) != {str(i) for i in keep if i != RESTORE}:
        raise ValueError("Original approval does not cover exactly the seven remaining scenes")
    if len(proof.get("minor_visual", {})) > 1:
        raise ValueError("Saved scenes exceeded the existing minor-variation limit")
    checked_voice=read("stage_checkpoints.json")["voice-en"]
    if (checked_voice["status"]!="complete" or checked_voice["run_id"]!=ORIGINAL
            or checked_voice["files"].get(str(CACHE/"timeline_en.json"))!=digest(CACHE/"timeline_en.json")):
        raise ValueError("No verified original English narration checkpoint")
    OUTPUT.mkdir(exist_ok=True)
    # The previous renderer cached accepted frames but discarded the rejected pixels.
    # Recreate just that scene from the same plan/anchor; never mark it approved.
    lock = read("style_lock.json")
    shot = story["shots"][RESTORE]
    image0 = CACHE/"character_anchor.png"
    prev = CACHE/"scene_000.jpg"
    if digest(prev) != accepted["0"]:
        raise ValueError("Saved composition reference changed")
    for i in keep:
        if checked_voice["files"].get(str(CACHE/f"en_{i}.wav")) != digest(CACHE/f"en_{i}.wav"):
            raise ValueError("Original narration hash mismatch")
        if i != RESTORE and digest(CACHE/f"scene_{i:03d}.jpg") != accepted[str(i)]:
            raise ValueError("Approved imagery hash mismatch")
    refs=[compact_image(p.read_bytes()) for p in (image0, prev)]
    note=repair_feedback(read("scene_qc_attempts.json"),RESTORE)
    prompt=("Draw one original vertical 2D scene. Reference 0 is the permanent character, "
            "reference 1 is the same character in an approved shot. Keep the figure identical. "
            "Show the complete narrated gesture clearly, with the index finger visibly pointing "
            "at the target where called for. No text or logos. Scene: "+shot["image_prompt"]+
            " Narration: "+shot["narration"]+" Previous issues to correct: "+note+
            " Character: "+lock["dna"]["character_bible"])
    raw=cloudflare_reference_image(prompt,[(r["mime_type"],r["data"]) for r in refs],"portrait")
    check_image(raw)
    replacement=OUTPUT/"scene-02-unreviewed.jpg"
    with Image.open(io.BytesIO(raw)) as image:
        ImageOps.fit(image.convert("RGB"),(720,1280),method=Image.Resampling.LANCZOS).save(replacement,quality=94)
    audio = OUTPUT/"narration.wav"
    lines, durations, clips = [], [], []
    with wave.open(str(audio),"wb") as merged:
        for i in keep:
            shot = story["shots"][i]
            narration = script["beats"][i]["narration"]
            if shot["scene_id"] != i or shot["narration"] != narration:
                raise ValueError("Narration no longer matches the approved scene")
            image = replacement if i==RESTORE else CACHE/f"scene_{i:03d}.jpg"
            voice = CACHE/f"en_{i}.wav"
            if i!=RESTORE and digest(image) != accepted[str(i)]:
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
    final=OUTPUT/"English-full-preview.mp4"
    b.encode_short_delivery(concat,audio,subtitle,final,styled_captions=styled)
    b.run("ffmpeg","-v","error","-xerror","-i",str(final),"-f","null","-")
    if abs(b.duration(final)-sum(durations))>.25:
        raise ValueError("Preview audio/video duration mismatch")
    print("Full preview only: seven verified scenes and one recreated unreviewed shot; original voice intact")


if __name__=="__main__":
    main()
