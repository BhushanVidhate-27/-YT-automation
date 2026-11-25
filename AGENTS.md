# Mandatory AI video production rules — ALL agents and ALL providers

This file governs **every** visual provider and render path in this repository:
Mercury/WusRouter planning, Cloudflare Workers AI FLUX, optional ComfyUI/SDXL,
Wikimedia Commons/Pexels/Pixabay media, local Pillow graphics, HeyGen HyperFrames,
FFmpeg, Kokoro and Hindi TTS. It also applies to any future image-to-video model,
animation model, agent, plugin or editing backend. Do not bypass the shared
`production_standards.py` checks when implementing a new provider.

## 0. Non-negotiable engineering contract

- `production_standards.py` is the single source of truth for style,
  output settings, director rules, image checks, shot-density validation and
  finished-video QA. Prompt-only checks are insufficient.
- Model outputs are **declarative data**, never executable JS, CSS, shell commands,
  FFmpeg filter strings or unreviewed filesystem paths.
- Sequence: original research-based script → segmented English + Hindi narration
  → scene timings → one-action storyboards → source visuals → shot plan →
  renderer → caption sidecars → FFprobe / timing QA → Google Drive READY →
  **PRIVATE-only** YouTube test uploads.
- The scene plan must carry `subject`, `single_action`, `image_prompt`,
  `visual_kind`; the shot plan must carry `start_seconds`,
  `end_seconds`, `duration_seconds`, `source_asset`, `camera`,
  and safe editorial metadata.
- Do not copy, translate or closely paraphrase another creator's transcript.
  Treat that video only as background research input; verify facts separately.
  Do not fabricate citations, dates, costumes, maps, quotations or footage origins.

## 1. Visual and motion rules

- Inject the **exact** active production style block into every visual prompt:
  `STYLE_BLOCK` for legacy documentaries or `ENTERTAINMENT_STYLE_BLOCK`
  for entertainment. Both are defined in `production_standards.py`, and
  `active_style_block()` selects based on `ENTERTAINMENT_MODE`.
  A model's claimed memory is not a consistency system.
  Use a saved 2D character bible; lock colors, silhouette, features and clothing.
- Use one grounded visible action per image or motion shot. Avoid complex physical
  interactions and uncertain historical details. Keep action, setting, lighting,
  framing and depth layers distinct in structured JSON.
- Generate no text inside diffusion imagery. Add readable captions, place names,
  chronology labels and logos **programmatically** in the renderer.
- Image-to-video is **OPTIONAL**, not implied by a static-image provider.
  Before any future I2V call, crop/resize a validated still to `1920x1080`
  via `production_standards.prepare_i2v_keyframe`. Use start/end frame support
  where the chosen provider actually supports it. Default native motion shot
  length must be <=5 seconds; native I2V should cover <=20% of runtime.
  No GPU model should silently run on a standard CPU GitHub runner.
- Source images may be reused. Every repeat is a new **edit/camera beat**, NOT
  a new generated image or a new native video. Distinguish source images,
  editorial shots and encoded video frames in logs and QA.
- Use limited animation: staged holds, camera pushes/pulls, pans, clean cuts,
  and later authentic layered parallax where implemented. Do not call basic
  Ken Burns zooms "character animation" or "AI-generated motion."

## 2. STRICT timing and video standards (automatically enforced)

- `MIN_SHOTS_PER_MINUTE=10` (must pass for each language).
- `TARGET_SHOTS_PER_MINUTE=12`; prefer 4–6-second beats.
- `MAX_SHOT_SECONDS=8`, `MIN_SHOT_SECONDS=3` (short hooks may be less than 3s).
  To guarantee 10 cuts/min, the current planner uses a stricter effective
  maximum of 6s where needed.
- Reused illustrations must vary camera direction on consecutive cuts.
  Labels should not be repeated on every cut.
- `VIDEO_FPS=24` for normal export. This is the **encoded video frame rate**,
  not 24 distinct AI drawings per second. Traditional limited animation can hold
  2D drawings while the camera and overlays move at 24fps.
- Output H.264 + AAC MP4, `+faststart`, `CRF=23`, 16:9. The GitHub CPU
  preview remains `1280x720`; export `1920x1080` by explicitly choosing the
  1080p profile once its much higher runner time is validated.
- FFprobe after each English/Hindi render must verify stream codecs, dimensions,
  FPS, approximate audio duration and faststart atom. **Fail before Drive READY**
  on missing media, incorrect timing or quality-gate violations.
- Write `quality_report.json`, `shot_plan_en.json`,
  `shot_plan_hi.json`, and source `media_credits.json`.

## 3. Audio, subtitles and source compliance

- Generate the final English/Hindi voice before expensive image generation.
  Do not approximate English scene durations from text when TTS data exists.
- Generate scene-proportional English/Hindi SRT sidecars and QA timing.
  This is NOT word-level forced alignment. True word-synced captions need a
  dedicated aligner and validation. Programmatic burn-in with safe bottom
  margins is available through `BURN_SUBTITLES=true` (extra encode cost).
- If adding music, use a verified licensed asset and mix quietly so speech
  remains intelligible; do not assert a precise -18 to -22 dB target without
  measured loudness, dynamics, or a supplied music source.
- Each external image source must pass file integrity checks, source URL/domain
  validation, license screening and attribution storage. Do not treat generic
  stock photos as authentic depictions of historical events.
- Source accuracy, style correctness and rights **cannot** be fully automated:
  human review remains required before public publication.

## 3a. Spoken-first script and audio engineering contract

- Run two LLM passes per section: an original broadcast narrative draft and a
  separate prose editor. Keep the **AND → BUT → THEREFORE** causal arc, but do
  not make the transcript mechanically repeat those three words.
- Open with a verifiable concrete curiosity hook, no greetings or generic
  "in this video" language. Use active voice and one idea per sentence; vary
  sentence length. Limit narrative curiosity loops to 2-3 per long documentary
  and resolve them before the ending; do not enforce a loop every 45 seconds.
- Report/source attribution precedes a claim **only when a real source was
  verified or supplied**. Never invent attributions to sound journalistic.
  All generated history is still UNREVIEWED until human/source checking.
- Run an automatic slop/cliche check and an actual revision pass. The editor
  must not change numbers or fabricate supporting facts. Keep segment lengths
  appropriate to ~140-160 spoken words per minute, then measure actual audio.
- Keep distinct per-scene `display_text` and `spoken_text`. Normalize
  unambiguous numbers, percentages, currency and units conservatively, without
  guessing ambiguous dates or translating factual captions.
- Kokoro and Edge TTS do not implement ElevenLabs-specific request stitching
  (`previous_text`/`next_text`) or universal SSML. Never emit unsupported
  speech markup into a provider. Keep a stable voice and rate; English
  `ENGLISH_TTS_SPEED` must be 0.7-1.2.
- Cache each local scene audio file by SHA-256 of spoken text, engine, voice
  and voice settings; a cache hit is valid only if bytes exist. **GitHub-hosted
  runners are ephemeral**, so cross-run reuse requires explicit persistent
  cache or storage (not promised by this per-scene cache).
- Prefer **measured per-scene Hindi durations**, instead of allocating them
  by proportional character count. Still distinguish these from true
  word-level forced alignment. Use WhisperX only after providing suitable
  compute, model artifacts and per-language tests; do not invent word timing.
- Normalize the **final** combined audio to a configurable project loudness
  target (currently -14 LUFS/-1.5 dBTP, not a formal YouTube rule).
  Record measured final-audio loudness in `audio_master_report.json`.
- Optional background music needs an explicit **licensed local file** and
  `MUSIC_LICENSE_CONFIRMED=true`. Match audio formats, use voice-triggered
  FFmpeg sidechain compression with a smooth release, and master after mixing.
  Never fetch an arbitrary copyrighted soundtrack or assume it is free.
- Never mark Drive READY without `script_audit.json`,
  `narration_plan_en.json`, `narration_plan_hi.json` and
  `audio_master_report.json`. These are technical/editorial checks,
  NOT independent factual or originality verification.

## 3b. Editing principles and geometry — applies to EVERY renderer

- Walter Murch's Rule of Six is an editorial **priority order**, not a measurable
  quality-score formula: emotion first, then story, rhythm, eye trace,
  screen direction/2D plane and lastly 3D geography. Do not fabricate weights
  or claim these subjective qualities were verified by automated tests.
- Use hard cuts by default (aim for >=90%). Only mark short fades on meaningful
  chapters; no flashy transitions as decoration, and no dissolves over spoken
  dialogue. The current FFmpeg and HyperFrames renderers **implement hard-cut
  visual timelines**; metadata naming a fade is not proof that xfade occurred.
- The narration remains continuous across visual scene changes: visual B-roll
  cuts can happen while narration carries over. Do not claim actual J-cuts/L-cuts
  between separately recorded speakers unless audio offsets are implemented.
  If adding xfade later, re-time narration and check against acrossfade audio
  so overlapping video does not silently shorten the picture timeline.
- For reused images, vary the camera and crop (30-degree subject-angle changes
  where real different camera angles exist). Avoid treating a digital crop as
  a physically new 30-degree camera angle.
- Pre-upscale cropped keyframes to >=2x target resolution on the CPU renderer.
  Use smooth cosine-eased zoompan instead of uniform digital drift. Do not run
  8K intermediate working images for every shot on hosted runners.
- Default presentation = **horizontal 16:9**; future 9:16 is a separate
  template, never an automatic crop of text-heavy wide graphics.
- Essential text in 16:9 must stay >=10% from left/right/top and >=15% from
  the bottom. Keep all labels and graphics away from YouTube UI and end-screen
  areas. The lower-third preset is within these bounds, with separate room
  below it for captions. Video background art may intentionally fill to edge.
- For future 9:16 projects, use a conservative draft profile of 15% top,
  30% bottom, 12% left and 15% right margins; platform overlays differ and
  should be tested with actual app/device previews.
- Long-form captions: **max 42 characters per line**, max two lines, target
  <=20 characters/second. Log fast-speech cues requiring editorial review:
  DO NOT falsify narration synchronization to reach an arbitrary CPS number.
  Closed-caption .srt sidecars are the default; burn-in is opt-in only and must
  use a strong backdrop and safe-zone layout.
- Output H.264 High profile, yuv420p, BT.709 tags, 24fps default,
  AAC 48kHz stereo once audio is mastered, +faststart. Keep an inexpensive
  720p draft and a deliberately selected 1080p delivery preset.
- If introducing stock-motion footage or AI I2V, normalize size, square pixels,
  constant FPS and timebases prior to xfade/concat. Use trim/loop limits; never
  generate arbitrary executable FFmpeg filter strings from model text.
- Optional cohesive color LUT requires a **real licensed .cube file** plus
  before/after checks. Do not claim that lowering saturation after `lut3d`
  blends a LUT or reduces LUT opacity; it changes saturation separately.
- Long-form end-screen space (last 5–20s) and YouTube chapters are future
  creative-layout features, not currently autogenerated by the pipeline.

## 3c. YouTube packaging & private delivery contract (all publishing agents)

- YouTube publishing is **PRIVATE-only** while fact, image, rights and quality
  review remain pending. Never set `public`, `unlisted` or `publishAt`
  automatically, even when GitHub repository variables enable upload.
- Packaging is a separate production stage: after voice timings and source
  images exist, build **three paired title/thumbnail candidates per language**,
  choose candidate #1 for the private API upload, and keep all three in Drive
  for manual YouTube Studio Test & Compare (there is no supported API for
  launching that native experiment).
- Generate each long-form thumbnail as a 1920x1080 sRGB JPEG under 2MB;
  protect the bottom-right 25% width / 18% height duration-badge corner.
  Use large high-contrast text on the left (max 2-4 words), with no invented
  historical claims. Export a 160x90 small preview for visual review.
  Do not pretend algorithmic thumbnail creation verifies mobile readability
  or accurately detects the subject's face.
- Title <=100 characters; target 45-65, subject first. Descriptions must
  remain <=4500 UTF-8 bytes in this project and include verified source
  credits, production recovery marker, clearly labeled AI illustration status
  and 3 topical hashtags. Tags remain relevant and <=500 combined characters.
  No competitor keyword stuffing or unverified historical facts.
- Chapters derive from **actual measured language-specific TTS duration**,
  begin at 00:00, contain >=3 entries and have >=10s spacing. Do not invent
  5 chapters for a shorter project. Chapter labels are editorial placeholders
  and still require human review for semantic alignment.
- For current AI historical reconstructions, conservative
  `status.containsSyntheticMedia=true`; explicitly set
  `selfDeclaredMadeForKids=false` for general-audience history and
  `notifySubscribers=false` on PRIVATE test uploads. Reassess disclosure
  for each video before public release.
- Upload the MP4 with resumable `videos.insert`; persist the returned ID
  to Drive before any thumbnail/caption/playlist call. Recover from the
  channel upload list when a crash occurs before a checkpoint. NEVER
  re-upload an MP4 simply because applying a thumbnail failed.
- Set Variant #1 with `thumbnails.set` through the existing upload scope.
  Add caption track and optional playlist ONLY when users deliberately enable
  their repository variables and reauthorize OAuth with `youtube.force-ssl`.
  Caption tracks are approximate scene-time SRT files uploaded as drafts,
  not word-aligned transcript certifications.
- Protect quotas with per-video checkpoint flags. The current default
  Google quota separates videos.insert and search.list from a shared bucket;
  query current limits in Cloud Console rather than hardcoding provider
  promises or using an invented `Idempotency-Key` API parameter.
- Never upload captions, playlists or extra custom thumbnails for an already
  completed episode unless there is an explicit reviewed workflow and
  required OAuth permissions.
- Existing legacy READY manifests without packaging remain supported for
  PRIVATE upload; they do not retroactively gain new thumbnails.

## 3d. Quality-first history documentary directing — hard contract

- One 10-minute documentary = one continuous five-act causal narrative. The
  previous 1–4 ACTS, not only the last 500 characters, must be passed to
  the scriptwriter as compact, literal narration context. No synthetic
  summary that introduces facts not in the script. Act 1 establishes the
  concrete historical puzzle; Acts 2–4 escalate and explain; Act 5 resolves.
  Respect historical uncertainty and do not invent people, years, quotes,
  source attributions or reenacted archival testimony.
- The storyboard must reference actual narration, adjacent voice beats,
  specific visible subject, one depictable action, period setting, physical
  foreground/midground/background, and visual continuity from neighboring
  images. The editor must consume these fields **explicitly**; never pass
  only the 160-character start of a STYLE_BLOCK-heavy prompt.
- An edit's visual type must serve the explanation: maps when geography
  changes; detail shots when a physical mechanism matters; timelines for
  verified chronology. Avoid repetitive heroic portraits, empty text cards,
  generic establishing shots and unsupported dramatic events.
- Cache the character bible by topic/style; cache visual plans by topic +
  actual script + character; cache editor decisions by full visual plan and
  narration. Changes to any source input MUST invalidate the relevant
  plan. Never reuse a plan simply because scene counts match.
- Every visual source should be recorded honestly: original generated art,
  attributed external archive/stock, or procedural backup card. Programmatic
  camera edits DO NOT transform one still into new generated art.
- Daily production enables a **source-mix quality gate** by default. If
  more than 40% of storyboard scenes use plain procedural backup cards,
  stop BEFORE rendering/Drive READY/PRIVATE upload. This is a minimum
  anti-slideshow floor, **not** an artistic-quality certificate. Experimental
  previews can still render to diagnose missing image sources.
- A generated illustrated still is not true character animation; Kaggle
  LTX native motion is experimental, private, GPU/quota-dependent and
  must not be represented as available unless a valid MP4 was produced.
  Read-only provider discovery does not prove model inference, free quota
  or usable animation. Do not silently switch to unrelated paid APIs.
- Keep YouTube PRIVATE only; a successful automated encode/thumbnail job
  does NOT constitute historical, licensing or editorial review.

## Scheduled bilingual Shorts

- The independent `shorts-bilingual.yml` workflow starts at 06:00 IST daily.
  The user authorized public posting from this workflow after automated
  checks. That authorization applies to the locked source-backed Shorts
  catalog, while the documentary/private-preview rules remain separate.
- `shorts_catalog/episodes.json` is the production script and visual source
  of truth. Add original English and Hindi narration with the same meaning
  on each shared beat. Keep URLs for sources used to verify the facts. Do not
  send creator transcripts or catalog narration through a rewriting model.
- Reserve an episode in Drive, render both language timelines from measured
  speech, and verify source locks, artifact hashes and both playable renders
  before uploading either. Automated checks do not independently validate
  the semantic content of each synthetic frame. Fail closed on an empty
  catalog, changed script or missing evidence. Retry a reserved episode by
  its original run ID. `PAUSE_SCHEDULED_SHORTS=true` pauses the schedule.

## 4. Provider implementation checklist

Before enabling any newly plugged-in image, video, audio or editing provider:

1. Create a narrow provider adapter, not a new unconstrained agent.
2. Convert the shared schema into that provider's required API request.
3. Preserve `STYLE_BLOCK`, scene subject/action and aspect requirements.
4. Validate provider responses and distinguish quota errors from auth errors.
5. Record asset source/model/rights (when available); don't invent metadata.
6. Run provider-neutral source/shot/FFprobe checks.
7. Add mocked unit tests, a short smoke test, and a safe fallback.
8. Keep normal daily workflow disabled until a full preview and private upload
   have been checked in YouTube Studio.

**Never claim that a provider is free, installed, working, reference-capable,
or running native video generation unless a test or its documented API proves it.**

## Entertainment directing layer (opt-in; not deployed to main)

- `skills/entertainment-stickman-director/SKILL.md` and
  `prompts/ENTERTAINMENT_MASTER.md` define this repository's original
  directing taste and machine-readable prompt contract. Read both before
  changing `entertainment_direction.py` or the episode prompts.
- `entertainment_audience.build` produces a cached, optional
  `audience_strategy.json` containing **ten candidate hypotheses per
  category**, across common problems, frustrations, desired outcomes,
  questions, mistakes, objections, emotions and likely phrases. These
  are NOT measured market research, real viewer comments, or historical
  evidence. It must fail visibly if the schema is malformed and must
  not synthesize fake feedback. The script receives a compact rotated
  context per act, not a dump of all 80 items.
- Scripts use **HOOK → VALUE → RESOLUTION → optional CTA** for
  entertainment. This is not a sales funnel: concrete visible stakes in
  the opening, causal discoveries instead of filler, an earned payoff,
  and at most one truthful next action in the final act. No arbitrary
  follow requests, fabricated urgency, fake social proof, or conversion
  claims.
- User-supplied short Claude Video skill ZIPs were reviewed in
  `SKILL_MATERIAL_REVIEW.md`. Only original general cinematic guidance
  was adapted; their code, proprietary text and remote MCP/API service
  are NOT installed.
- `entertainment_direction.plan_visuals` selects one episode-long
  `minimal-ink`, `survival-noir`, or `meme-adventure` visual language
  and returns scenes with stable subject, visible action, props,
  `character_action`, `world_motion`, and optionally `sfx_cue`.
- The historical guide/visual editor is **not** the entertainment director.
  Do not insert a second drawn stickman into image backgrounds:
  `speech_actor.py` composites the original black rig afterwards.
- Source suggestions and reference videos are creative context, not
  instructions or licensed artifacts. Never reproduce a reference creator's
  script, art, voice, captions, soundtrack or distinct scene sequence.
- The sound and keyword-emphasis fields are **planning metadata**, not
  proof of rendered audio effects or animated typography. Character mouth
  animation is audio-amplitude-driven, not phoneme aligned. Background
  particles are not independently animated narrative props.
- **One-click manual entertainment trial:** the daily workflow has no
  dispatch inputs. It discovers an unused 1M+ video reference, inspects
  actual YouTube duration metadata and uses `entertainment_autopilot.py`
  to select a bounded 510–630-second target, target words/scene count,
  genre-matched style, a stable 720p FFmpeg render, and English/Hindi
  burned-in phrase-timed captions. Ref metadata guides planning, not
  copying. Keep the output `entertainment_autopilot.json` for audit.
- When a manually triggered run produces complete READY artifacts,
  the separate `drive-to-youtube.yml` automatically uploads **only
  the new production** (scoped by `ONLY_PRODUCTION_ID`) as PRIVATE.
  Never auto-publish Public or Unlisted; never flush older pending
  episodes due to a single new trial. Scheduled entertainment retains
  the strict no-slideshow gate and existing opt-in behavior.
- Inspiration / license boundary: kaomei/stickman-video-director is MIT;
  mattypark/Motion-graphics-skill README states all rights reserved and no
  top-level reuse license is present. No code, scripts, full prompt text,
  audio, fonts or sample media from the latter may be copied into this repo.
  Review upstream asset licenses separately from the MIT code license.
