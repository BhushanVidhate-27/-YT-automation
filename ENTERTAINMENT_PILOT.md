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

## One-click manual entertainment trial (no settings)

After the PR is merged and its prebuilt GHCR image has been published,
open **Actions → Daily documentary production to Drive → Run workflow**,
select **main**, and click **Run workflow**.

The workflow automatically discovers a 1M+ view YouTube reference,
inspects duration metadata, derives a bounded 8.5–10.5-minute
original episode target, selects an episode-long genre-appropriate art
style, calculates target words/scenes, generates English and Hindi,
burns readable **phrase-timed** captions into the videos, and hands off
to Drive. A **successful manually triggered** run automatically
invokes the existing uploader for just that episode, always with
**YouTube Private** visibility. Scheduled runs keep their separate
existing opt-in policy. There is no need to choose `entertainment_mode`,
`trial_upload`, `renderer`, `video_quality` or other switches.

This remains an experiment: preview the private MP4s for actual actor
animation, scene repetition, caption pacing and audio quality.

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

## Private trial upload policy

Successful **manually triggered** entertainment runs use the trial
bypass for unverified artistic no-slideshow and fallback-image
quality checks; they still require technically valid media and the
complete Drive READY.json artifact set. The separate, otherwise
unchanged private uploader is now triggered **automatically for that
single production ID** after successful Drive handoff. It uploads
English and Hindi as **Private**, not public. Other old READY videos
are excluded by `ONLY_PRODUCTION_ID`. Scheduled runs retain their
previous conservative opt-in; trials are not monetization-ready.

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

## Reference-aware unattended decisions

`entertainment_autopilot.py` inspects the discovered YouTube video
`contentDetails.duration` (not the video media), then caps a
reference-derived target to **510–630 seconds** for predictable CPU
cost. It automatically selects `TARGET_WORDS_PER_ACT`,
`TARGET_SCENES`, style, FFmpeg renderer, 720p encoding and
burned-in SRT captions. The target and real audio/video lengths are
reported separately: YouTube metadata is a pacing signal, not a
promise to reproduce or match a reference video exactly.

The runtime decisions are stored in
`output/entertainment_autopilot.json` for debugging. Any missing
reference length falls back to 600 seconds, with the reason reported.

## Performance upgrade (follow-up)

Entertainment narration is now synthesized as individually captioned phrases in both languages. SRT boundaries use measured utterance lengths; this is not forced word/phoneme alignment. Extra synthesis calls may increase latency and service rate-limit exposure. The actor travels across the screen on walk/run shots and supports a small hand-attached prop library (torch, book, rope, key). Procedural low-volume sound cues are mixed at scene starts. Actual decoded shot frame variation is reported, but camera motion can contribute to that metric. The strict animation gate remains closed: complete scene geometry, general object interaction, true phoneme alignment, source-video visual analysis and human quality approval remain outstanding. No public publishing enabled.

The follow-up records Kokoro predicted phoneme durations and English token boundaries, plus Edge TTS Hindi word-boundary events when the service provides them. English actor visemes use the predicted model durations with an audio-energy fallback. These are not independently forced-aligned phonemes; Hindi still uses amplitude-driven mouth motion. Both timing JSON sidecars are diagnostic artifacts. No strict quality flags are promoted based on model metadata alone.

The procedural scene library now has a synchronized hand/prop contact model for opening a door/chest and pulling a lever/rope. The director must choose an explicit supported interaction; other shots retain the original actor/environment path. A selected English literal narration phrase can appear briefly as a highlighted on-screen emphasis. The generated distant illustration remains a static set, and the strict gate stays fail-closed until broad scene coverage and actual review are demonstrated.

Reference discovery now reads aggregate public chapter timing and, only when a matching locally available authorized MP4 is explicitly enabled, measures approximate reference cut rates and motion. Cut rates affect the bounded autopilot shot budget. Without such a clip, the default cloud workflow remains metadata-only; no unauthorized downloads or copied reference content. The local reference root is optional and normally absent on ephemeral GitHub runners.

## Layered sets and Hindi performance
Entertainment shots now use opaque original animated sets instead of displaying the generated still as a background: forest, water, city, cave, interior, desert, mountains and space. Each set animates independently of the actor, effects and camera. Generated illustrations remain available for packaging and as source metadata. The vocabulary is limited, not arbitrary AI-generated native video; strict unattended production remains blocked pending visual review. Hindi now uses measured Edge word boundaries and eSpeak Hindi grapheme-to-phoneme predictions to drive mouth shapes, with audio-energy fallback. These are inferred intra-word timings, not forced acoustic alignment.

Authorized Drive reference analysis: optionally set `REFERENCE_MEDIA_LICENSE_CONFIRMED=true` and `REFERENCE_MEDIA_DRIVE_FOLDER_ID` to a folder containing a rights-cleared MP4 named exactly `<YouTube video id>.mp4`. Only a unique matching video up to 300 MB is downloaded to a temporary directory, analyzed and removed. The normal one-click workflow still works without this configuration; it explicitly reports metadata-only reference analysis. New offline media integration tests exercise both language output paths with synthetic test audio, not live Kokoro/Edge/provider credentials. Live full-length testing remains mandatory after merge and image publication. No new GPU fees or public upload path.

## Unattended writing recovery
The per-act word range is now a preference (85–112% of the remaining budget, within the existing 190–325 hard bounds). Later acts adapt to previous lengths; the best clean first-person draft survives failed repairs. The exact rejection category and safe provider token counts/finish reasons are recorded, with no raw prompts or secrets. Missing provider usage remains null, not zero. A `length` finish reason is treated as truncation. Failed runs cache discovery and validated sections for reruns of the same GitHub run only; a fresh dispatch starts a new episode. The actual TTS-duration gate and private-only delivery policy are unchanged. No model or paid service changes.
