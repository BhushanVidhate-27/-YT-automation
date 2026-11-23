# YouTube packaging + upload agent (2026, verified current API)

This module makes **three title/thumbnail variants** for EACH English/Hindi
documentary, stores their metadata in Drive, and privately uploads the video
with candidate #1, using the original episode ID as a retry checkpoint.

## Default behavior, existing GitHub secrets remain valid

1. Produce English/Hindi videos, measured narration and QA as before.
2. `youtube_packaging.py` creates `packaging_en.json`,
   `packaging_hi.json`, `thumbnail_en_1..3.jpg`,
   `thumbnail_hi_1..3.jpg`, and 160x90 mobile visual previews.
3. All packaging JSON and six full-sized images go to the Drive episode
   before the READY manifest. Preview JPEGs are kept in local output and
   not uploaded to Drive.
4. The Drive-to-YouTube consumer uploads videos as **PRIVATE**, sets
   `selfDeclaredMadeForKids=false`,
   `containsSyntheticMedia=true` (conservative for AI history reconstructions)
   and `notifySubscribers=false`.
5. Consumer applies thumbnail variant #1 per language and checkpoints
   `video_id` → `thumbnail_set` separately in Drive to avoid MP4 duplicates.
   YouTube Studio has the other two candidates available from Drive.
6. If a READY manifest was generated before this upgrade, it still uploads
   privately using the prior metadata path, without a custom thumbnail.

## Existing variables

Repository variables under Settings → Secrets and variables → Actions:
- `ENABLE_DAILY_PRODUCTION=true`: optional daily 01:00 IST generation
- `ENABLE_PRIVATE_UPLOAD=true`: uploads every ready episode PRIVATE
- `GOOGLE_DRIVE_FOLDER_ID`: unchanged existing folder

These are **not modified by this PR**. You can still manually trigger
`drive-to-youtube.yml` with `upload_private=true`.

## Optional: upload timed captions or assign playlists

These require a different Google OAuth grant than the currently authorized
`youtube.upload`+ `youtube.readonly` token:

- Grant `https://www.googleapis.com/auth/youtube.force-ssl` in addition to
  the existing scopes using the **same OAuth client ID and secret**. Regenerate
  the YouTube refresh token on your own computer and replace only the
  corresponding GitHub secret; **never post it in chat or logs**.
- Set `ENABLE_CAPTION_UPLOAD=true` to add the language-matching SRT
  track as a **DRAFT**, since captions are only proportional scene-time
  estimates, not forced word alignment. The uploader checks for an existing
  same-name track before retry.
- Optionally set `YOUTUBE_PLAYLIST_EN` and/or `YOUTUBE_PLAYLIST_HI` to
  **existing playlist IDs**. The uploader checks for membership before
  adding videos, preventing most duplicate playlist entries.
- Do not toggle these on with the original narrow refresh token; that can
  cause OAuth failures in the uploader. No extra scopes are needed for
  basic PRIVATE video + thumbnail uploads.

## Thumbnail and metadata rules

- 1920x1080, 16:9 JPEG <=2MB, bottom-right timestamp zone clear.
  Visual source comes from existing generated images at early/middle/late
  scenes. Captions/text are composited in Pillow; no image diffusion API
  is called just to make thumbnails.
- Source can depict a subject under the left text. Face alignment, visual
  legibility at mobile scale, and uniqueness must still be approved by human.
- Three distinct title/text variants and a 160x90 preview per image.
- Title <=100 characters. Descriptions safely <=4500 UTF-8 bytes and include
  chapters based on measured voice duration, scholarly/archival credits
  derived from source metadata, AI-reconstruction notice, and 3 hashtags.
- Chapters start at 00:00, >=3 chapters, >=10-second spans. They are
  structural editorial labels; the agent does not independently certify
  factual chapter boundaries.
- All uploads remain PRIVATE regardless of variables; review for historical
  accuracy, licensing, misleading visual claims and audience designation
  before changing any privacy setting manually.

## API facts, current docs

- [videos.insert](https://developers.google.com/youtube/v3/docs/videos/insert):
  100 upload calls daily default quota bucket, notifySubscribers flag,
  containsSyntheticMedia and made-for-kids status fields.
- [thumbnails.set](https://developers.google.com/youtube/v3/docs/thumbnails/set):
  up to 50MB (but we intentionally cap at 2MB), supports youtube.upload.
- [captions.insert](https://developers.google.com/youtube/v3/docs/captions/insert):
  requires youtube.force-ssl, costs 400 shared quota units.
- [playlistItems.insert](https://developers.google.com/youtube/v3/docs/playlistItems/insert):
  requires youtube.force-ssl/youtube and costs 50 units.
- [YouTube Studio native A/B test](https://support.google.com/youtube/answer/16391400):
  native Test & Compare happens in Studio, not the Data API.
- [YouTube chapters rules](https://support.google.com/youtube/answer/9884579):
  00:00 start, >=3 timestamps and >=10 seconds per chapter.
- [Altered/synthetic content disclosure](https://support.google.com/youtube/answer/14328491):
  photorealistic meaningful alterations require disclosure; animation/script
  assistance alone can be exempt. Our cautious true default is not a
  declaration that every illustration would legally require it.

**No live test or public publication is performed by adding this code.**
After CI, run a new 720p documentary and verify both private videos and their
thumbnails in YouTube Studio.
