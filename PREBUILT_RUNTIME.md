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

### Your one-click first trial

1. Merge PR #11 after its CI checks pass.
2. Wait for the **Build preinstalled video runtime image** action on
   `main` to publish the initial GHCR image (after merging).
3. Open **Actions → Daily documentary production to Drive → Run workflow**.
   Select **main** and click **Run workflow**. **There are no manual
   technical inputs**. This single click starts the whole private trial:
   - Discover a 1M+ view reference, research an original topic, and fetch
     the video's real YouTube duration metadata.
   - Choose target runtime automatically, **bounded to 8.5–10.5 minutes**.
     A reference longer/shorter than that is capped for CPU budget, not
     copied. Without duration data, the default is 10 minutes.
   - Infer `minimal-ink`, `survival-noir` or `meme-adventure` from
     genre; set narration words per act and number of scenes from
     target duration.
   - Use stable FFmpeg/CPU 720p with the original animated stickman.
     Avoid optional Kaggle GPUs and experimental renderers.
   - Generate both English/Hindi narration, SRT subtitle files,
     and readable **burned-in captions** (phrase timed, not word-aligned).
   - Render, validate technical output, report artistic limitations,
     and upload the finished package to Google Drive READY.json.
   - On successful manually triggered production, the existing
     `Google Drive to YouTube uploader` automatically uploads
     **only this new episode** as **PRIVATE** videos (both languages).
4. Watch both private videos in YouTube Studio. They are **not** made
   Public or Unlisted. Report visual problems so we can improve scenes,
   voice, captions and narrative pacing. Code CI does not prove quality.

The auto-private uploader is tightly scoped by
`ONLY_PRODUCTION_ID=gha_<run_id>_<run_attempt>`, so a newly finished
manual trial cannot silently upload old READY episodes. Scheduled
production retains its existing explicit opt-in behavior.
If the automatic uploader fails, the output remains in Drive and can
be retried through its separate advanced/manual workflow.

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
- **YouTube stays empty:** automatic PRIVATE upload happens only after
  a successful **manually started** production run. Check that the
  `Google Drive to YouTube uploader` workflow followed the Drive READY
  handoff; inspect OAuth scopes/quota if it failed. Scheduled runs
  remain dry-run unless explicitly enabled.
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
