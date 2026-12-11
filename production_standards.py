"""Enforceable documentary production standards shared by director, editor and QA.

Important: source illustrations != video frames != editorial shots. We target
>=10 meaningful camera/asset beats per minute but do not claim that reusing an
image generates independent animation.
"""
import json
import math
import os
import subprocess
from pathlib import Path
import editorial_profiles as profiles

STYLE_BLOCK = (
    "CONSISTENT ORIGINAL VISUAL STYLE: 2D hand-painted historical storybook "
    "illustration, clean expressive ink contours, restrained watercolor textures "
    "and cel shading, ochre/parchment/indigo/rust palette, consistent character "
    "proportions, readable silhouettes, historically plausible material details, "
    "foreground/middle/background depth layers, cinematic natural light, "
    "16:9 landscape, no typography or logos, no embedded captions or watermarks; "
    "non-photographic, non-3D."
)
ENTERTAINMENT_STYLE_BLOCK = (
    "ORIGINAL 2D STICKMAN ENTERTAINMENT ENVIRONMENT: cinematic hand-drawn "
    "line-and-painted story world for an independent animated black stickman host, "
    "clean legible ink silhouettes and meaningful separate foreground, middle "
    "and background layers, physically usable props and scene geography, "
    "coherent ink contours and cel-color, readable action staging, 16:9 landscape, "
    "no baked typography, logos, captions or watermarks, no stock-photo collage, "
    "non-photographic and non-3D. DO NOT DRAW THE STICKMAN: the original character "
    "is inserted by a separate procedural animation rig."
)


EXPLAINER_STYLE_BLOCK = (
    "ORIGINAL EDUCATIONAL INK EXPLAINER: clean hand-drawn black ink outlines, "
    "warm off-white paper background, simple expressive recurring human figures, "
    "consistent character proportions, sparse muted accent colors, flat 2D shapes, "
    "one instantly readable concept, generous negative space, clear object silhouettes, "
    "connected visual continuity between neighboring sentences, 16:9 landscape, "
    "no text, logos, watermark, photorealism or 3D rendering."
)


def active_style_block():
    """Lock the visual family by mode, without changing historical episodes."""
    if os.getenv("EXPLAINER_MODE","false").lower()=="true":
        return EXPLAINER_STYLE_BLOCK
    return (ENTERTAINMENT_STYLE_BLOCK
            if os.getenv("ENTERTAINMENT_MODE","false").lower()=="true"
            else STYLE_BLOCK)


LONG_OPENING_SECONDS=120
LONG_HOOK_MAX_SECONDS=3
LONG_OPENING_MAX_SECONDS=5
LONG_BODY_MAX_SECONDS=10
CAMERAS=("push_in","pull_out","pan_left","pan_right","hold","detail")
SHOT_KINDS=("illustration","timeline","map","chapter","detail")
ALLOWED_TRANSITIONS=("cut","fade")
ALLOWED_OVERLAYS=("none","date","location","chapter")


OPENING_VISUAL_DIRECTION=(
    "For rows marked opening_beat, show a concrete action, object or problem "
    "from the title immediately and pay off part of that question early. "
    "Change what the viewer learns at each beat: action, reaction, consequence "
    "or a readable detail motivated by the current sentence. Prefer distinct "
    "artwork over replayed setups; no decorative cuts with no new information. "
    "Do not invent historical details or contradict narration. "
)


def opening_visual_beats(scenes):
    # Prompt-time estimate at 150 words/minute. The renderer enforces
    # the actual opening window from measured narration independently.
    markers=[];words=0
    for scene in scenes:
        markers.append(words<300)
        words+=len(scene.split())
    return markers


def setting(name,default,cast):
    raw=os.getenv(name,str(default))
    try: value=cast(raw)
    except (ValueError,TypeError) as exc:
        raise ValueError("Invalid production setting "+name+"="+repr(raw)) from exc
    return value


def policy():
    min_rate=setting("MIN_SHOTS_PER_MINUTE",10,int)
    target_rate=setting("TARGET_SHOTS_PER_MINUTE",12,int)
    min_length=setting("MIN_SHOT_SECONDS",3,float)
    max_length=setting("MAX_SHOT_SECONDS",8,float)
    fps=setting("VIDEO_FPS",24,int)
    width=setting("VIDEO_WIDTH",1280,int)
    height=setting("VIDEO_HEIGHT",720,int)
    if not 6<=min_rate<=target_rate<=24:
        raise ValueError("Shot rates must satisfy 6 <= min <= target <= 24")
    if not 1<=min_length<=max_length<=12:
        raise ValueError("Shot length must satisfy 1 <= min <= max <= 12 seconds")
    if 60/target_rate>max_length:
        raise ValueError("Target shots/minute cannot satisfy MAX_SHOT_SECONDS")
    if not 20<=fps<=60 or width<1280 or height<720 or width%2 or height%2:
        raise ValueError("Use even HD dimensions and video frame rate 20-60 fps")
    if abs(width/height-16/9)>0.01:
        raise ValueError("Current documentary renderer supports 16:9 only")
    return {"orientation":"16:9",
            "text_safe_zone":profiles.safe_bounds(width,height),
            "caption_cpl_limit":profiles.MAX_CAPTION_CPL,
            "caption_cps_target":profiles.TARGET_CAPTION_CPS,
            "min_shots_per_minute":min_rate,
            "target_shots_per_minute":target_rate,
            "min_shot_seconds":min_length,
            "max_shot_seconds":max_length,
            "fps":fps,"width":width,"height":height,
            "image_reference_width":1920,"image_reference_height":1080,
            "max_i2v_seconds":5,"max_i2v_runtime_fraction":0.2}


def director_rules():
    """Stable instructions, repeated to each model call, not mythical API memory."""
    if os.getenv("EXPLAINER_MODE","false").lower()=="true":
        return ("Original question-led educational explainer. One clear visual per spoken "
                "sentence or meaningful clause; show cause and effect with adjacent frames. "
                "Use the locked ink illustration style, not photorealism or cinematic scenery. "
                "Keep recurring subjects recognizable, and use closeups, diagrams and "
                "simple object comparisons. Hold art while its sentence plays, then cut. "
                "No invented historical details, labels, quotations or claims of verification. "
                "Return only the requested JSON schema.")
    return (
        "Production brief: STORYBOARD-FIRST. Return original narration and structured "
        "visual notes; 2D historical illustrated style is locked for the whole episode. "
        "Depict ONE simple action per shot, period-correct clothing/objects, clear "
        "foreground, middle ground and background. Avoid long or complex multi-person "
        "physical interactions. AI image prompts may NEVER request readable text, "
        "logos or captions: add those in the editor. Make visual changes every 4-8 "
        "seconds, targeting 12 shots/minute, minimum 10. Reuse a consistent source "
        "illustration using different crops or camera movement rather than producing "
        "unnecessary images. Prefer animated diagram/timeline/map treatments for "
        "causality and chronology. Narration is authoritative for scene timing. "
        "Use limited animation (holds, parallax-style pans, deliberate cuts), "
        "not imagined native video motion. Real I2V is optional for no more than "
        "20 percent of runtime, max 5 seconds per segment, only when an available "
        "licensed model and compatible reference images have been explicitly configured. "
        "Never create fabricated historical quotes, flags, dates or misleading archival "
        "claims. Opening must establish a historically accurate hook in 2-3 seconds. "
        "Return only the requested JSON schema; do not output code, shell commands, "
        "FFmpeg expressions or unverified facts."
    )


def validate_storyboard(plan,expected):
    if len(plan)!=expected:raise ValueError("Storyboard is missing visual scenes")
    for i,entry in enumerate(plan):
        if entry.get("index")!=i+1:raise ValueError("Invalid storyboard scene index")
        prompt=entry.get("image_prompt","")
        if not prompt or active_style_block() not in prompt:
            raise ValueError("Missing verbatim style block for scene "+str(i+1))
        if len(prompt)>1900:raise ValueError("Image prompt exceeds provider limit")
        if len(str(entry.get("single_action","")))<8:
            raise ValueError("No distinct visible action in scene "+str(i+1))
    return True


def validate_timeline(durations,edits,min_rate=None,max_seconds=None):
    if not durations or len(durations)!=len(edits):
        raise ValueError("Invalid storyboard timeline length")
    cfg=policy()
    min_rate=cfg["min_shots_per_minute"] if min_rate is None else min_rate
    max_seconds=cfg["max_shot_seconds"] if max_seconds is None else max_seconds
    seconds=sum(float(t) for t in durations)
    rate=60*len(durations)/seconds if seconds>0 else 0
    explainer=os.getenv("EXPLAINER_MODE","false").lower()=="true"
    long_form=any(shot.get("long_form_pacing") for shot in edits)
    if explainer and not long_form and any(shot.get("source_scene")!=i or shot.get("camera")!="hold" or shot.get("beat")!=0 for i,shot in enumerate(edits)):
        raise ValueError("Explainer must hold one distinct art beat per spoken segment")
    if not explainer and rate+1e-6<min_rate:raise ValueError(
        "Video edit density %.1f below minimum %d shots/minute"%(rate,min_rate))
    if any(not math.isfinite(float(t)) or float(t)<=0 or (not explainer and float(t)>max_seconds+1e-5) for t in durations):
        raise ValueError("Shot exceeds maximum length or has invalid duration")
    transition_stats=profiles.transition_policy(edits)
    elapsed=0.0
    for i,shot in enumerate(edits):
        if long_form:
            limit=(LONG_HOOK_MAX_SECONDS if i==0 else
                   LONG_OPENING_MAX_SECONDS if elapsed<LONG_OPENING_SECONDS-1e-6 else
                   LONG_BODY_MAX_SECONDS)
            limit=min(max_seconds,limit)
            if float(durations[i])>limit+1e-5:
                raise ValueError(f"Long-form shot {i+1} exceeds {limit:g}s at {elapsed:.2f}s")
            elapsed+=float(durations[i])
        if shot.get("camera") not in CAMERAS:
            raise ValueError("Unsupported camera on shot "+str(i))
        if i:
            prior=edits[i-1]
            if (shot.get("source_scene")==prior.get("source_scene")
                and shot.get("beat")!=prior.get("beat")
                and shot.get("camera")==prior.get("camera")):
                raise ValueError("Reused frame must get a different camera treatment")
    return {"shots":len(durations),"seconds":round(seconds,2),
            "shots_per_minute":round(rate,2),
            "max_shot_seconds":round(max(durations),2),
            "hard_cut_fraction":transition_stats["hard_cut_fraction"],
            "reused_image_shots":sum(1 for s in edits if s.get("beat",0)>0),
            **({"opening_window_seconds":LONG_OPENING_SECONDS,
                "opening_shots":sum(float(s["start_seconds"])<LONG_OPENING_SECONDS for s in edits),
                "opening_max_shot_seconds":round(max(
                    float(t) for t,s in zip(durations,edits)
                    if float(s["start_seconds"])<LONG_OPENING_SECONDS),2)} if long_form else {})}


def visual_source_quality(total, generated, archive_or_stock, procedural_fallback,
                          max_fallback_fraction=0.40, *, original_editorial=0):
    """Honest source-mix gate, not an AI metric for artistic quality.

    Prevent a documentary made mostly of plain procedural backup cards from
    silently reaching the private YouTube handoff.
    """
    counts=(int(generated),int(archive_or_stock),int(procedural_fallback),int(original_editorial))
    if total<=0 or any(x<0 for x in counts) or sum(counts)!=total:
        raise ValueError("Visual source counts do not match storyboard")
    if not 0<=float(max_fallback_fraction)<=1:
        raise ValueError("Invalid visual fallback threshold")
    fraction=counts[2]/total
    return {
        "scenes":total,"ai_illustrations":counts[0],
        "attributed_archive_or_stock":counts[1],
        "procedural_backup_cards":counts[2],
        **({"original_editorial_schematics":counts[3]} if counts[3] else {}),
        "procedural_fraction":round(fraction,3),
        "minimum_usable_source_fraction":round(1-float(max_fallback_fraction),3),
        "passes_source_mix_gate":fraction<=float(max_fallback_fraction),
        "does_not_certify_visual_quality":True,
        "authentic_i2v_motion_verified":False,
    }


def validate_source_image(path):
    """Validate bytes/dimensions after EVERY image generator or stock provider."""
    from PIL import Image
    file=Path(path)
    if not file.exists() or file.stat().st_size<1000:
        raise ValueError("Missing or invalid source illustration: "+str(file))
    with Image.open(file) as img:
        img.verify()
    with Image.open(file) as img:
        width,height=img.size
        if width<512 or height<512:
            raise ValueError("Source visual below minimum 512x512: "+str(file))
        return {"file":str(file),"width":width,"height":height}


def ffprobe(path):
    completed=subprocess.run([
        "ffprobe","-v","error","-show_entries",
        "format=duration:stream=codec_type,codec_name,profile,width,height,avg_frame_rate,pix_fmt,color_space,color_transfer,color_primaries,sample_rate,channels",
        "-of","json",str(path)
    ],capture_output=True,text=True,check=True,timeout=60)
    return json.loads(completed.stdout)


def _fraction(raw):
    a,b=(str(raw).split("/",1)+["1"])[:2]
    return float(a)/float(b) if float(b) else 0.0


def validate_video(path,expected_seconds,config=None,require_mastered=False):
    cfg=config or policy()
    file=Path(path)
    if not file.exists() or file.stat().st_size<50000:
        raise ValueError("Output video missing or too small: "+str(file))
    data=ffprobe(file)
    video=next((s for s in data.get("streams",[]) if s.get("codec_type")=="video"),None)
    audio=next((s for s in data.get("streams",[]) if s.get("codec_type")=="audio"),None)
    if not video or not audio:raise ValueError("Missing video or audio stream")
    if video.get("codec_name")!="h264" or audio.get("codec_name")!="aac":
        raise ValueError("Output must use H264 video + AAC audio")
    if int(video.get("width",0))<cfg["width"] or int(video.get("height",0))<cfg["height"]:
        raise ValueError("Video does not meet required output dimensions")
    fps=_fraction(video.get("avg_frame_rate","0/1"))
    if abs(fps-cfg["fps"])>0.45:
        raise ValueError("Unexpected output FPS: "+str(fps))
    if video.get("pix_fmt")!="yuv420p":
        raise ValueError("Output must be 8-bit yuv420p")
    if video.get("color_space")!="bt709" or video.get("color_primaries")!="bt709" or video.get("color_transfer")!="bt709":
        raise ValueError("Output must carry BT.709 SDR tags")
    if video.get("profile")!="High":
        raise ValueError("Output must use H.264 High profile")
    if require_mastered and (
        str(audio.get("sample_rate"))!="48000" or int(audio.get("channels",0))!=2
    ):
        raise ValueError("Final AAC audio must be 48kHz stereo")
    duration=float(data.get("format",{}).get("duration",0))
    if abs(duration-float(expected_seconds))>max(3.0,float(expected_seconds)*0.015):
        raise ValueError("Audio/visual duration mismatch: %.2fs vs %.2fs"%(duration,expected_seconds))
    with file.open("rb") as stream:
        first_chunk=stream.read(1024*1024)
    moov_pos=first_chunk.find(b"moov")
    mdat_pos=first_chunk.find(b"mdat")
    if moov_pos<0 or (mdat_pos>=0 and moov_pos>mdat_pos):
        raise ValueError("MP4 lacks faststart atom before media payload")
    return {"path":str(file),"seconds":round(duration,2),
            "orientation":"16:9","text_safe_zone":profiles.safe_bounds(video["width"],video["height"]),
            "video_profile":video.get("profile"),"color_space":"bt709",
            "width":video["width"],"height":video["height"],"fps":round(fps,3),
            "video_codec":"h264","audio_codec":"aac",
            "faststart_verified":True}


def prepare_i2v_keyframe(source,target):
    """Resize/crop to 1920x1080 for future optional I2V; no I2V is invoked."""
    from PIL import Image,ImageOps
    with Image.open(source) as src:
        fitted=ImageOps.fit(src.convert("RGB"),(1920,1080),
                            method=Image.Resampling.LANCZOS)
        Path(target).parent.mkdir(exist_ok=True,parents=True)
        fitted.save(target,quality=93)
    return Path(target)
