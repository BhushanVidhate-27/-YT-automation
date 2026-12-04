# Ancient-history image Short (private preview)

The simpler image-first path creates a 9:16 historical explainer from a short
reviewed script and **actual image-model illustrations**, not procedurally drawn
characters. It reuses one character/art description across the episode and records
the source IDs and image hash for each beat. No cinematic director, AI video model,
daily workflow changes, or publishing permissions are involved.

## GitHub Actions

- **demo** replays the Roman-bath preview using checked-in, OpenAI image-generated
  storyboard art. It uses no external image-generation quota. The studio voice is
  not used: the demo now uses Kokoro's local neural narration with exact captions.
  Select the cheaper-to-install eSpeak draft option only when needed.
- **generate** reads a new EN/HI brief using the [example JSON](../creative/ancient-image-short/hypocaust-hi.json).
  Keep it to four to six scenes, with a visual direction and source IDs for each.
  It uses the configured Hindi-backup Workers AI FLUX.1 Schnell credentials, keeps
  one art prompt per beat, and does not retry or switch providers if one fails.
  Only set `ANCIENT_IMAGE_FREE_CONFIRMED=true` after verifying that account is
  on Workers Free or that those requests fit verified remaining free allocation.
  This opt-in guard does not measure the real account balance.
- Inspect the art and preview before release. The example sources support the
  heating explanation but do not certify the model-drawn reconstruction. Workflow
  output is an artifact, not a YouTube upload. The actual provider may draw wrong
  props, lettering, or inaccurate architecture, and prompt reuse isn't a guarantee
  of character continuity. Do not publish a mismatched frame.

## Local reproducible mode

With Pillow, FFmpeg with subtitles support, eSpeak NG, and Noto Sans Devanagari:

```sh
python ancient_image_short.py render creative/ancient-image-short/hypocaust-hi.json out \
  --art creative/ancient-image-short/hypocaust-image-model.jpg \
  --art-source "OpenAI ImageGen storyboard (pre-generated)"
```

For new image-model work without invoking FLUX, supply a directory of approved
`01.jpg` ... `06.jpg` (one file per beat) or a true 2x2 four-panel model image.
`--caption-only` permits an offline silent comparison; it does not substitute
procedural art. Use portrait assets with breathing room around the main action.

The Actions preview defaults to Kokoro (Hindi `hf_alpha` or English `am_michael`). The model weights download on first use, but narration runs on the runner, not a paid speech endpoint. Locally choose `--voice-model kokoro` with the same dependencies; the eSpeak CLI default remains available for an offline draft. Captions retime to each generated line. The mix is speech-only, with a high-pass filter and a loudness target of -16 LUFS.


## Thumbnail suggestion

Every new preview brief carries an editor-written `thumbnail_label` with exactly
two or three words, in the same language as the Short. Name the subject or
visible clue and leave a question the video answers. Avoid generic hype or
giving away the whole reveal. For the Roman bath, “गरम फ़र्श कैसे?” tells a
viewer what the hand and floor mean, even without the title. The compositor
uses a high-contrast label away from the reviewed gesture and prop. If there is
no safe space, it gives the label a separate band rather than hiding the subject.
Check the result at small phone size.

A beat may declare `thumbnail: {role: "hook", subject_box: [x0, y0, x1, y1]}`
in normalized image coordinates. Mark a first-frame visual curiosity as `hook`,
an honest supporting detail as `proof`, a generic shot as `context`, or a reveal
to omit as `spoiler`. Keep the focal box around the face, gesture and essential
prop. Unannotated beats are only context candidates and require editorial review.
The selector excludes spoilers and unreadable frames, prioritizes story role, then
compares contrast and background detail at small size. It will preserve key
elements rather than impose a portrait crop that cuts them off. A guess about a
good image is not a claim about click-through rate.

The artifact supplies `thumbnail.jpg` (clean 9:16 crop of approved artwork),
`thumbnail-video-frame.jpg` (actual video frame for reference), and the ranking
with timecode in `thumbnail-report.json`. Compare at phone size. Neither is applied
to YouTube automatically. See [YouTube's thumbnail tips](https://support.google.com/youtube/answer/12340300?hl=en)
and [how verified accounts can apply a Shorts thumbnail in Studio](https://support.google.com/youtube/answer/72431?hl=en).
