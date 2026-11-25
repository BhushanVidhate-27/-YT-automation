# Daily history documentary automation

The producer and uploader are independent GitHub Actions workflows:

1. `.github/workflows/daily-documentary.yml`: scheduled **01:00 IST** (19:30 UTC previous day) if `ENABLE_DAILY_PRODUCTION=true`. Finds an unused history video at least five years old with at least one million YouTube-reported views; asks Mercury for an **independent** angle using search metadata; generates an original bilingual documentary with Cloudflare and FFmpeg/HyperFrames; uploads deliverables to Drive.
2. `.github/workflows/drive-to-youtube.yml`: starts on successful producer completion and retries on schedule at 05:30 IST. Scans Drive episode folders containing `READY.json`. Defaults to **dry run**; after explicitly enabling private upload, uploads both languages as **PRIVATE**, records IDs in manifest, and searches recent YouTube uploads to minimize duplicates after a crash.

## Required GitHub repository Secrets

Already likely present from the previous prototype:
- `MODEL_BASE_URL`, `MODEL_API_KEY`, `MODEL_NAME` (Mercury 2.5 or another OpenAI-compatible JSON text model)
- `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`
- `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`

New Drive authorization secrets:
- `GOOGLE_CLIENT_ID` — OAuth desktop client ID (may match YouTube client if scopes and consent are properly configured)
- `GOOGLE_CLIENT_SECRET` — corresponding OAuth client secret
- `GOOGLE_DRIVE_REFRESH_TOKEN` — **new refresh token** obtained with user consent for Google Drive API scope `https://www.googleapis.com/auth/drive`

Required GitHub Actions **Variable**:
- `GOOGLE_DRIVE_FOLDER_ID` — ID of a folder owned by that authorized Google account. Enable the Google Drive API in the Google Cloud project.

Optional GitHub Actions **Variables** (safe defaults are false):
- `ENABLE_DAILY_PRODUCTION=true` — enables the 01:00 IST cron job. Keep false until Drive and YouTube permissions work.
- `ENABLE_PRIVATE_UPLOAD=true` — permits automatic **private-only** YouTube uploads. Keep false until tested.

YouTube OAuth refresh token must have consent to both `youtube.readonly` and `youtube.upload`. Refresh tokens cannot silently acquire new scopes. Obtain a new token with the necessary permissions if your existing refresh token only grants `youtube.upload`. With OAuth apps in **Testing** and external users, refresh tokens can expire in ~7 days. Obtain the correct scopes using the Google Cloud console and consent flow; do not paste secrets in GitHub issues or chat.

## Safety and current limitations

- The standard documentary uploader submits private uploads. Public Shorts posting has its own workflow and setting below. Review historical content, video rights, licensed imagery and accuracy before public release.
- Video transcripts are **background research only**: use distinct original narrative structure and commentary, not reused narration or close paraphrasing. The job can use title/description when no caption file is available. `yt-dlp` caption fetching can fail or be restricted.
- Research currently **does not independently check cited historical claims**; editorial output is UNREVIEWED. Do not assume LLM-generated accuracy.
- Drive `READY.json` is uploaded last, after verifying Drive file sizes. It is not a guarantee that uploaded historical claims or visuals are publishable.
- Episode folders are keyed by unique GitHub run ID and attempt. Used source IDs are recovered from Drive manifests. If the upload to Drive fails before READY, that run may select the same source again; partial folders may remain for manual cleanup.
- The uploader is idempotent for normal retries using Drive manifest YouTube IDs and recovery markers in the most recent ~250 channel uploads; very old uploads beyond that window cannot be fully deduplicated automatically.
- YouTube uploads consume API quota. Two uploads daily may be subject to service limits and unverified-project restrictions; these workflows do not bypass them.
- The video render may take longer than the schedule buffer; use the workflow run status to monitor. Scheduled GitHub workflows can run late.
- Video render remains 720p, with English Kokoro, Hindi Edge TTS and approximate Hindi scene alignment. HyperFrames remains selectable, FFmpeg default.
- `workflow_run` triggers after production completes; Drive folders themselves don't invoke a webhook. The uploader cron is a recovery mechanism.
- If daily production lacks configuration, the job is skipped. An on-demand manual run will validate missing configuration and fail with an explanatory error.

## Safe launch sequence

1. Verify `Documentary Python checks` and `HyperFrames 5-second smoke test` succeed.
2. Create a Drive folder and authorize Drive OAuth; add the new secrets and folder variable.
3. Reauthorize YouTube with the two scopes as needed.
4. Manually run **Daily documentary production to Drive**, selecting `ffmpeg` initially.
5. Inspect both videos and metadata on Drive. Use **Google Drive to YouTube uploader** in dry-run mode first.
6. Set `ENABLE_PRIVATE_UPLOAD=true`; run uploader and verify both YouTube videos are PRIVATE and the Drive manifest contains IDs.
7. After validation, set `ENABLE_DAILY_PRODUCTION=true`.

To deliver at exactly 06:00 IST, introduce a separate approved scheduling/publication stage after editorial review; current pipeline intentionally does not auto-publicize unreviewed videos.

## YouTube Shorts posting

**Shorts — bilingual motion** runs daily at **6:00 AM IST** from the default branch. GitHub may start scheduled jobs late. It selects an unused episode from `shorts_catalog/episodes.json`, saves the locked plan to Drive, creates shared motion footage, and edits English and Hindi Shorts to their separately measured narration. After both pass technical checks, it uploads both publicly and verifies their YouTube status. The schedule starts production at 6:00 AM IST and publishing follows the render. No ChatGPT session, script model gateway, Supadata or Zernio account is needed for this job.

The daily job uses only the checked-in episode catalog. Add distinct source-backed topics, original paired narration, and visual beats there before the catalog runs out. Every episode ID is reserved in Drive before rendering. The workflow stops when it has no unused episode. To pause only the cron job, set the repository variable `PAUSE_SCHEDULED_SHORTS=true`.

Run **Shorts — bilingual motion** from Actions. The `posting` input supports:

- `drive-only` saves both finished Shorts to Drive and Actions for review.
- `public` explicitly posts both English and Hindi Shorts from that run using the YouTube Data API.
- `repository-setting` follows the Actions repository variable `ENABLE_SHORTS_PUBLIC_UPLOAD` for manually dispatched runs and the existing push trigger. An absent variable defaults to Drive delivery. The daily schedule publishes publicly unless paused.

To post a reviewed pair already delivered to Drive, run **Shorts — resume public upload** with the original bilingual production run ID. This uses that run's `SHORTS_READY.json` and recovers recorded YouTube IDs. The selected-video test and the standalone **Run me — Shorts** vector preview are separate workflows. The preview is for Drive review and does not create the bilingual upload manifest.

If rendering stopped after saving its Drive plan, start **Shorts — bilingual motion** with `resume_run_id` set to the original run ID. It reuses the saved scripts and topic. If Edge TTS fails or its speech cannot fit the shot timing, the workflow regenerates all Hindi narration with one Kokoro voice.

The automated publishing gate checks the source-backed scripts against the catalog, verifies checksums on both rendered files downloaded from Drive, and checks media, motion and playback. It does not independently judge the semantic accuracy of every AI-generated shot. Keep visual instructions literal and limited to the sourced explanation.

Public Shorts use the existing `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, and `YOUTUBE_REFRESH_TOKEN` with `youtube.upload` and `youtube.readonly`. `ENABLE_PRIVATE_UPLOAD` and Zernio settings control the separate documentary uploader. For a video already uploaded privately, change its visibility in YouTube Studio or authorize the `youtube.force-ssl` scope for the API workflow that updates existing uploads in place.

## Optional Kaggle image-to-video

Set the repository variable `KAGGLE_NOTEBOOK_OWNER` to the Kaggle profile slug
and the Actions secret `KAGGLE_API_TOKEN` to a current Kaggle API token. The
Kaggle account needs notebook access, internet access and available GPU quota.
Dispatch **Daily documentary production to Drive** with FFmpeg and
`kaggle_motion` enabled. After reviewing that preview, set the repository
variable `ENABLE_KAGGLE_MOTION=true` to opt scheduled runs into motion generation.

Each enabled run submits a private Kaggle script containing up to three resized
AI illustrations and their motion prompts. The script remains private in the
Kaggle account after the run. The workflow waits up to 20 minutes for Kaggle,
then falls back to stills if the job or downloaded clips are unusable. Check
`quality_report.json` for the number of motion shots used in each language. Motion clips are spread across
the episode with at least one intervening shot. The same source clip can be used
in both versions, with cuts timed to each language.

## Optional Zernio private YouTube delivery

Connect your YouTube channel in Zernio by choosing its owner or Brand Account
in the Google consent flow. Copy the connected YouTube account ID from Zernio
and create a Zernio API key. Store the key in the GitHub Actions secret
`ZERNIO_API_KEY` and set the repository variables `YOUTUBE_UPLOAD_PROVIDER=zernio`
and `ZERNIO_YOUTUBE_ACCOUNT_ID=<connected account ID>`. Keep the existing
YouTube OAuth credentials for duplicate detection, privacy checks, and
any configured caption and playlist steps. They must access the same channel.

The uploader stays in dry-run mode until private upload is explicitly enabled.
Zernio's storage supplies fetchable media URLs, so the MP4 and thumbnail leave
Drive before delivery. The YouTube video itself is submitted as private.
Zernio's API key does not replace channel authorization. Zernio supports up to
5 GB per presigned media upload, and channels must be verified for videos
longer than 15 minutes.

If a post is pending, retry with the same provider and account. The next run
checks its stored post ID. If submission was interrupted before a post ID was
saved, it reuses the same idempotency key within its retry window. An expired
ambiguous submission needs reconciliation in Zernio or YouTube Studio.
