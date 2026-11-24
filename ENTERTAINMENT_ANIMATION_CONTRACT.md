# Entertainment-first stickman production — implementation contract

Status: implementation branch; NOT production-ready. Keep existing production/upload defaults unchanged until verified.

## User-approved creative contract
- Find reference videos with >=1,000,000 reported YouTube views across mysteries, true stories, internet controversies, survival and entertaining history. Rank with age-adjusted view velocity and relevance. Store source URL and metrics.
- Analyze accessible transcripts for pacing, hook, narrative techniques and topic facts; never copy narration, close paraphrases, video frames or clips. Verify factual claims independently.
- Write original first-person scripts spoken by a recurring classic black stickman directly to viewers, with expressive eyes, blinking, mouth animation, gestures, locomotion, and consistent design/voice.
- Determine length from reference pacing and original story needs; approximately ten minutes is a preference, not a hard limit.
- Zero slideshow footage, static-image filler, or mere Ken Burns pan/zoom. Require meaningful animation throughout.
- Create independent English and Hindi narration, lip sync, titles, captions, thumbnails and source attribution.
- Remotion for animated composition; FFmpeg for audio processing, encoding and validation. Keep legacy FFmpeg/HyperFrames as non-production fallback only; do not silently degrade animation.
- Preserve Drive delivery and private-only YouTube upload. Do not enable public publishing automatically.

## Delivery stages and acceptance tests
1. Discovery: 1M+ threshold, deduplication, source provenance, missing-transcript fallback.
2. Script: original five-act or topic-appropriate narrative, continuity, evidence checks, first-person dialogue.
3. Character: deterministic SVG/React rig, stable geometry and expression presets; frame-based blinking, eye direction, phoneme/mouth cues, gestures, walks.
4. Storyboard: validated per-scene structured actions and backgrounds, independent of model-produced executable code.
5. Renderer: Remotion composition with duration derived from audio, 16:9, stable FPS; FFmpeg mastering and codec checks.
6. Motion QA: detect frozen intervals and still-background-only pan/zoom, check stickman movement, lip sync, audio and subtitle alignment; block Drive READY marker and private upload on failure.
7. Offline CI: unit tests, short actual Remotion/FFmpeg render, deterministic media validation, mocked Drive/YouTube idempotency.
8. Live preview: one 60–90s animated pilot, human visual review, then full episode and private Drive/YouTube handoff.

## Operational safety
No production enablement, paid provider use, public uploads, or secret changes without separate validation. Record per-stage checkpoints and actionable failure reports. This file is a specification, not proof the pipeline is implemented.
