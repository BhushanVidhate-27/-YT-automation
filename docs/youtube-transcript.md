# Export YouTube transcript

This independent workflow does not generate or publish any videos. It downloads an
existing caption track only when the authenticated account has permission to edit
that video's captions. It cannot export arbitrary third-party public transcripts
or transcribe audio when a caption track is absent.

## One-time setup

1. Enable YouTube Data API v3 in your Google Cloud OAuth project.
2. Authorize the correct YouTube account/channel with
   `https://www.googleapis.com/auth/youtube.force-ssl` and offline access to
   obtain a refresh token. The workflow only lists and downloads captions;
   the required Google OAuth scope itself is broader.
3. Set the repository Actions secrets `TRANSCRIPT_CLIENT_ID`,
   `TRANSCRIPT_CLIENT_SECRET`, and `TRANSCRIPT_REFRESH_TOKEN`. Do not put
   credentials in workflow inputs, code, or chat.

## Export

Open **Actions → Export YouTube transcript → Run workflow**. Enter a video URL
or ID and the caption language (for example, `en` or `hi`). Under the completed
run's **Artifacts**, download `youtube-transcript`. It contains the original
timestamped SubRip file and a plain-text transcript with timestamps per cue.
Artifacts are retained for 7 days and available to people with sufficient
repository access. Do not export private captions into a repo shared with people
who shouldn't see them.

A 403 can mean missing caption-edit permission, a missing OAuth scope, or a
Google API access/quota issue. If no track matches, check the language
and whether a caption track is available in YouTube Studio.

[YouTube caption download requirements](https://developers.google.com/youtube/data/reference/rest/v3/captions/download)
