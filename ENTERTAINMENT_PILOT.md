# Entertainment-first stickman pilot (NOT approved for daily release)

## Creative contract
- Find YouTube reference videos with **at least 1 million views** across mystery,
  survival, internet stories and entertaining historical adventures.
- Reference titles, view counts and transcripts are **research signals only**.
  Do not copy narration, scene order, specific jokes or other creative expression.
- One recurring original black stickman talks **directly to the audience**,
  in first person. Target approximately **10 minutes**, five acts, with
  humor, escalation and a resolved story, never a lecture.
- Stickman has a reusable procedural 2D rig: independent blink, mouth,
  gesture, leg-stride and head-bob frames. These are actual changing pixels,
  unlike an unchanged still image moving under a camera.
- The **no-slideshow** requirement is not yet met. Background scenes in
  this pilot may still be static images animated with Ken Burns. The
  character's rhythmic mouth is NOT phoneme-level lip sync. The character
  does not yet navigate scene geometry or physically interact with props.
  DO NOT claim this prototype meets production quality.
- Daily Drive → PRIVATE YouTube production remains on the original
  workflow. No automatic entertainment publishing is enabled.

## Test manually
After CI passes, on the preview workflow choose:
`entertainment_mode=true`, `stickman_pilot=true`,
`one_minute=false`, `renderer=ffmpeg`, `video_quality=draft-720p`.
Specify an original `entertainment_topic` such as
"A stickman accidentally lands in ancient Rome and has to escape."

This is a **10-minute experiment** and may use substantial CPU time.
Review the MP4 for actual mouth/eye/arm changes and obvious scene
repetition before further work.

## Required next engineering milestones before automatic upload
1. Add expressive 2D **scene rigs** and moving props, character walking
   across actual scene coordinates, foreground/background parallax,
   camera changes and object interactions. Static slide + blinking host
   is still insufficient.
2. Generate **speech-timed visemes** using measured audio or forced
   alignment; replace the pilot's rhythmic mouth.
3. Create an objective frame-difference/scene-motion QA that rejects
   static backgrounds, overly repetitive action loops, frozen characters
   and slideshow-like scene transitions.
4. Add retention-driven scene directing, sound design and character
   reactions that vary with the actual story, and human-review factual
   claims, licenses and visual quality.
5. Integrate entertainment discovery into the daily workflow only
   after the above gates pass. Preserve the Google Drive READY.json
   handoff and PRIVATE YouTube upload retry path.

**Important:** 1M views on a reference video is no guarantee of channel
growth or monetization. YouTube's reused/repetitious content policies
still apply to automatically produced content.

## Integrated production path (opt-in, fail closed)
The existing `daily-documentary.yml` now accepts manual
`entertainment_mode=true`, or the scheduled run can opt in with
`ENABLE_ENTERTAINMENT_PRODUCTION=true` while
`ENABLE_DAILY_PRODUCTION=true` remains enabled. It discovers an
original entertainment topic, runs the animated pilot, and calls
`entertainment_quality_gate.py` **before** the existing
`drive_handoff.py`. On success the same Drive READY.json manifest
and unchanged `drive-to-youtube.yml` uploader handle the episode,
with private-only upload. On gate failure, Drive gets no READY episode
and YouTube receives nothing.

**Current state:** The strict animation gate is intentionally expected
to FAIL because the pilot has no independently animated environment,
no verified prop interactions, and no speech-aligned mouth. This
prevents a false claim that a moving character over static slides meets
the zero-slideshow requirement. Do not turn on scheduled entertainment
production until those features are implemented and validated.

## Speech-driven actor progress
`speech_actor.py` now decodes each rendered language's actual voice track
and drives mouth openness from measured short-time speech energy. It
selects walk/run/point/surprised/talk performance from each shot's
structured action. This replaces the pilot's unrelated free-running
mouth cycle. **It is amplitude-reactive, not phoneme-accurate.**
The strict delivery gate continues to reject the episode until moving
environments and independently verified scene interactions exist.

## Explicit private trial uploads
For a manual experiment, run `Daily documentary production to Drive`
with `entertainment_mode=true`, `trial_upload=true`,
`renderer=ffmpeg`, `video_quality=draft-720p`.
This **reports but bypasses aesthetic no-slideshow and fallback-image
source-mix gates**, not technical render validation or required artifacts.
The episode still uses the same Drive READY.json protocol and the
unchanged PRIVATE-only YouTube uploader. Automatic uploader mode
requires the existing `ENABLE_PRIVATE_UPLOAD=true` repository variable;
otherwise uploader runs dry-run. Daily scheduled runs never use the
trial bypass. The trial may look repetitive and is not monetization-ready.
