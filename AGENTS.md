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

- Inject the **exact** `STYLE_BLOCK` into all generative image and I2V prompts
  before the provider call. A model's claimed memory is not a consistency system.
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
