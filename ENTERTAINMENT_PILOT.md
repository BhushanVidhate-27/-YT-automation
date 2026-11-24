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
  character's voice-energy-reactive mouth is NOT phoneme-level lip sync.
  Independent weather/particle overlays now move, but major background
  objects and physical character-to-prop contacts are not yet animated.
  The character does not yet navigate scene geometry.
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

## Remaining milestones before strict automatic production
1. Add expressive 2D **scene rigs** and moving props, character walking
   across actual scene coordinates, foreground/background parallax,
   camera changes and object interactions. Static slide + blinking host
   is still insufficient.
2. Upgrade speech-energy-reactive mouth motion to **phoneme-aligned**
   visemes for real lip sync; keep language-specific timing.
3. Create an objective frame-difference/scene-motion QA that rejects
   static backgrounds, overly repetitive action loops, frozen characters
   and slideshow-like scene transitions.
4. Add retention-driven scene directing, sound design and character
   reactions that vary with the actual story, and human-review factual
   claims, licenses and visual quality.
5. Validate an actual full-length English/Hindi preview and an opted-in
   PRIVATE Drive-to-YouTube test before enabling scheduled production.
   Discovery and the Drive READY.json handoff are already integrated;
   no uploader replacement is required.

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
to FAIL because the pilot has animated atmosphere but no verified
character-to-prop interactions, no full scene-state animation, and
no phoneme-aligned mouth. This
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

## New directing skills, styles, and reusable prompts

The new project-local `skills/entertainment-stickman-director/SKILL.md`
and `prompts/ENTERTAINMENT_MASTER.md` contain the showrunner,
visual-story, continuity, timing, and realistic review guidelines.
The actual Python director `entertainment_direction.py` applies them
to the LLM storyboard by choosing a **single** art style and emitting
actor/world motion directions that the existing renderers can consume.

The daily manual workflow exposes `entertainment_style`:
- `auto`: derive style from the researched genre
- `minimal-ink`: clean warm-paper ink with one accent
- `survival-noir`: painted shadow/light suspense
- `meme-adventure`: expressive and lightly painted comedic action

The image provider receives environmental artwork prompts with **no
second stickman**; `speech_actor.py` composes the recurring original
black actor, and `animated_environment.py` consumes scene-specific
world-motion metadata. `sfx_cue` and `caption_emphasis` are currently
**planning metadata** and are not yet independently encoded effects.

References / licensing: the source repository
`kaomei/stickman-video-director` is MIT-licensed, but its sample assets
still need independent rights review. `mattypark/Motion-graphics-skill`
does not provide a license authorizing us to copy its full prompts or
scripts; its README says all rights reserved. We translated broadly
applicable cinematic principles into original project-specific materials,
without vendoring either repo's media or restricted content.

**CI tests validate structure, prompts, sanitized enums and a small render
smoke test; they are not a visual acceptance review of a ten-minute film.**

## Audience study material + retention prompts (2026-11-24)

The user supplied three screenshots with the eight audience-empathy
questions and the Hook → Value → Solution → CTA framework, plus seven
small Claude Video skill ZIPs. Six ZIP skill documents were unique.
Their relevance and non-reuse decisions are recorded in
`SKILL_MATERIAL_REVIEW.md`; no third-party services/assets have been
installed or copied.

`entertainment_audience.py` asks our existing model for **ten plausible
ideas in each of eight dimensions** (80 hypotheses), validates them,
and saves `output/audience_strategy.json` with
`status=hypotheses_unverified`. This is speculative creative planning,
**not actual survey results, YouTube comments, demographics or proof**.
Bad model output is recorded and skipped rather than fabricating feedback.

The actual `documentary_v2.script()` path now supplies a compact
act-specific selection to `entertainment_script.py`. The writer uses:
- **Hook:** visible intrigue and real stakes in the opening seconds
- **Value:** discoveries, physical action, character reactions and payoff
- **Resolution:** answer the episode's premise, not just repeat the hook
- **Optional CTA:** at most one fitting action in act five, or none

`entertainment_direction.py` also records hook/value/resolution per
scene; this remains editorial metadata rather than a guarantee of video
retention. The actual graphics/captions/sound still need visual review.
These changes do not alter legacy documentary mode or the Drive
READY-to-PRIVATE YouTube handoff.
