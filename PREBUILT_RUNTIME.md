# Prebuilt video-production runtime and first private trial

The video jobs use a GitHub Container Registry (GHCR) image so each run
does **not** reinstall FFmpeg, Node.js, Python libraries, CPU PyTorch,
Kokoro, espeak-ng, Devanagari fonts, or the Kaggle CLI.

## What is installed

- Python 3.11 with `requirements.txt` plus pinned **CPU-only**
  `torch==2.8.0`
- FFmpeg and ffprobe with subtitle support
- `espeak-ng`, Noto fonts including extended fonts for Hindi
- Node.js 22, npm and npx
- Kaggle CLI for optional GPU inference configuration
- Git, certificates and commonly required media libraries

The Dockerfile is `Dockerfile.runtime`. The
`.github/workflows/runtime-image.yml` action builds it in pull requests,
and **pushes** tag
`ghcr.io/bhushanvidhate-27/yt-automation-runtime:py311-v1` to GitHub
Container Registry on the first merge to `main`.
Only the repository's GitHub Actions token is used for publishing;
**no personal access token needs to be supplied**.

Daily production and standalone preview-generation jobs pull the image
via `GITHUB_TOKEN` with `packages:read` permission. Provider-check
and the small Drive-to-YouTube uploader still use the lightweight host
runner because downloading the heavier PyTorch image for those tasks
could take longer than their minimal installs.

### Before running your first trial

1. **Merge PR #11 into `main`** after its unit checks and
   `Build preinstalled video runtime image` PR test succeed.
2. GitHub Actions automatically runs **Build preinstalled video runtime
   image** on `main`. Wait until its build and final image smoke test
   **succeed**. It will publish the GHCR image. Do not start daily
   production before this; the first pull will fail while it is absent.
3. In **Actions → Daily documentary production to Drive → Run workflow**,
   choose branch **main**, then:
   - `entertainment_mode = true`
   - `trial_upload = true` (allows imperfect animation, but preserves
     technical and required-file checks)
   - `entertainment_topic = A stickman gets trapped inside an ancient
     clock tower and must escape before midnight` (optional; it skips
     million-view discovery for a reproducible trial)
   - `entertainment_style = survival-noir` (or `auto`)
   - `renderer = ffmpeg`
   - `video_quality = draft-720p`
   - `captions = sidecar-srt` (fastest, .srt files in the READY bundle),
     or `burned-in` to test always-visible captions at extra CPU cost
   - `kaggle_motion = false`
4. Wait for the full bilingual render, quality/artifact checks and
   Drive READY handoff. The upload workflow will trigger after the
   successful production run, but remains **dry-run** unless the
   existing `ENABLE_PRIVATE_UPLOAD` repository variable is true.
5. For a **single explicit private upload without changing that
   repository variable**, run
   **Google Drive to YouTube uploader → Run workflow → upload_private=true**
   after the Drive handoff succeeds. The uploader sets privacy
   `private` and uses the existing idempotent Drive READY protocol.
6. Inspect English and Hindi videos in YouTube Studio, check captions,
   visual story progression, timing, and any repeated/free fallback cards.
   These trial videos are **not** automatically made public.

### What's intentionally not baked into the image

The optional HyperFrames renderer's headless browser and package may
still need their own npm/browser setup if selected. Use the default
FFmpeg renderer for the first stable trial. Hugging Face/Kokoro model
weights are not bundled inside the container: the existing Actions
model cache restores them when possible. A cold cache may download
them once (and external TTS/media providers still need internet).
Image pulls and model inference also take time; preinstallation does
**not** make a ten-minute 720p render instantaneous.

**After a dependency change:** update `requirements.txt` or
`Dockerfile.runtime`; the GitHub image workflow rebuilds on `main`.
Wait for success before trying the new environment.

### Troubleshooting

- **Image pull denied/not found:** verify the build/publish workflow
  finished successfully, GHCR package is linked to this repository
  and the daily job has `packages:read` permission. Do not store a
  personal access token in workflow YAML.
- **First build slow:** CPU PyTorch is a large wheel; subsequent image
  rebuilds can reuse BuildKit/GitHub cache layers.
- **Image works but Python/TTS fails:** check runner logs and
  `production-metadata` artifacts; provider credentials, quotas,
  network services and the mutable Kokoro model cache are separate
  from runtime dependencies.
- **YouTube stays empty:** default upload is a dry run.
  Manually run the uploader with `upload_private=true`; do not
  enable public uploads.
- **Entertainment production fails strict gate:** use explicit
  `trial_upload=true` for the imperfect private test. Strict no-
  slideshow animation/prop contacts are not yet certified.

## Security and retention

No OAuth refresh tokens or model API keys are built into the image.
GitHub injects secrets only into the runtime job. The package contains
ordinary redistributable runtime dependencies, not videos or previous
episodes. Build logs expose package versions but must never echo
credentials.

### Caption accuracy

The current English/Hindi SRT file timings are segmented from measured
narration *scene duration* and allocated proportionally to phrases.
They are **not word-for-word forced-aligned**. The `burned-in` option
makes these readable captions part of each MP4 without pretending they
are karaoke-style spoken-word highlights. A true word-aligned
captions/animation upgrade remains separate from the first-trial
reliability work.
