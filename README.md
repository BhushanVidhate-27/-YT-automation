# Automated History Documentaries

A free-tier-first prototype for creating original history documentaries. It researches a topic with a configurable OpenAI-compatible model endpoint, generates speech with Kokoro, collects Wikimedia Commons imagery, renders with FFmpeg, and optionally uploads through YouTube OAuth.

## Setup
1. Configure GitHub Actions secrets: `MODEL_BASE_URL`, `MODEL_API_KEY`, `MODEL_NAME`. Use a hosted model provider that explicitly permits unattended API calls; OpenCode itself is not a model provider.
2. For YouTube publishing, additionally configure `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`. Never commit credentials.
3. Run the workflow manually first. Publishing is **disabled by default** (`PUBLISH=false`).
4. Check the generated artifact, licensing attribution, and historical accuracy before enabling publication.

The workflow runs at 00:00 UTC (05:30 IST), aiming to prepare a video before 06:00 IST. GitHub scheduled jobs can be delayed; an exact 06:00 publication is not guaranteed. The YouTube API may restrict uploads from unverified projects. Free quotas and GitHub Actions compute are not guaranteed.

This repository does not copy other YouTube videos. It uses independently researched facts and licensed images. Image licenses/attribution must be checked before publication.
