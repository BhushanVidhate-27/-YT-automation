# Native YouTube thumbnail experiments for long videos

This workflow only **prepares** media and records results you enter. It cannot
start YouTube's concurrent experiment, fetch its results automatically, post
comments or hide likes. The [native A/B/C experiment](https://support.google.com/youtube/answer/16391400)
lives in desktop YouTube Studio. The [public thumbnail API](https://developers.google.com/youtube/v3/docs/thumbnails/set)
only sets one active thumbnail. Do not call it three times to emulate a test.

## 1. Build a Studio-ready pack

Run **Long thumbnail tests (Studio handoff)** with operation `generate`.
Use `pack-art` with a same-repo Actions run containing an artifact named
`long-thumbnail-art` with separately generated original `control.jpg`,
`evidence.jpg`, `emotion.jpg` (not stills extracted from the video), or run the
equivalent command locally. `fixture` runs a synthetic dry run without secrets
or provider requests.

Supply a JSON brief, for example:

```json
{
  "channel_id": "UCxxxxxxxxxxxxxxxxxxxxxx",
  "lang": "en",
  "title": "Did early humans keep one partner?",
  "label": "One Partner?",
  "art_brief": "Stick-figure camp characters and a burial clue, a subject actually discussed in the episode.",
  "comment": "Which clue surprised you most?"
}
```

Use the original channel's canonical ID and the video's final title; run separate
briefs for Hindi and English. Hindi labels use Devanagari, for example
`एक साथी?`. Use a 2–3-word localized label and a relevant creator question.
The label and video title are held fixed, so the three options test visual
angles (composition, palette, and subject emphasis), not individually isolated
design features. The existing default is first unless repeated native wins
justify moving another option first. The other two remain as exploration.

`generate` explicitly opts into up to **three** calls to the existing Cloudflare
FLUX.1 Schnell image provider using the chosen language-specific backup/English
keys. The model uses separate thumbnail-specific prompts; no video stills, no
route around provider rejections, no retries or paid fallback. Use `pack-art`
when generation is unavailable or not desired. Cloudflare quota, billing plan
and model availability remain governed by the account used. The workflow
requires the additional `allow_model_requests` checkbox.

Artifacts contain three distinct 1280×720 JPEG files, `manifest.json`,
`result-template.json`, `recommendation.json`, and `STUDIO.txt`. Check all
art at mobile display size for accuracy, readability and relevance before using
it; JPEG and near-duplicate checks do not replace editorial review. Do not edit
the JPGs after creating the pack: regenerate the pack if an asset changes.

```sh
python long_thumbnail_experiments.py pack --spec my-brief.json --art-dir my-original-art --out studio-pack
```

## 2. Launch on eligible desktop Studio

For the matching public long video, open **Content → Video details → A/B
Testing → Thumbnail only**. Upload the three files in A, B, C order, keeping the
title constant. Do not change the video title or thumbnail while the test is
running. Desktop Studio, advanced features, eligible long-form videos and
sufficient audience signals are required. Shorts, private and made-for-kids
videos don't qualify. Tests may take up to two weeks. The creator comment and
like-count checkbox are separate optional Studio/YouTube actions. This workflow
doesn't change the niche, upload videos, post comments or change any settings.

## 3. Record the native result and use it on later packs

In the video's **Analytics → Reach → Manage test**, wait for the final outcome.
Record the final exact video ID, outcome (`winner`, `performed_same` or
`inconclusive`), A/B/C watch-time share percentages as numbers, and the winning
slot only when Studio says Winner. Use the pack's `result-template.json`,
preserving the exact slot/digest mapping. Do not infer outcomes from CTR or
manually rotated thumbnails. Preserve the pack until the test finishes (the
Actions artifact lasts 30 days).

Run `import-result` with the pack run ID and the filled result JSON as
`payload`, or use the CLI:

```sh
python long_thumbnail_experiments.py record --manifest studio-pack/manifest.json --result result.json --out imported
```

The command validates the results, exact manifest identity, exact JPEG bytes,
and duplicate video/pack identifiers. It produces a canonical hexadecimal-name
JSON record and a separate recommendation. After reviewing the report against
Studio, commit **only** the hexadecimal-name record to `feedback/long-thumbnails/`
via a PR. Repo write access isn't granted to these actions. Future packs read the
reviewed ledger in the selected branch. An imported result does not affect new
packs until committed into that branch. A copied result is a human attestation
from Studio, not an independently fetched YouTube response.

A non-winner is useful for diagnosing sample size or offer similarity, but
does not train the recommendation. Learning is isolated to channel + language,
requires at least two native Winner results on different videos and a strict lead
over the next style. It changes only which visual angle is offered first, not
the title, niche, scripts, or anything currently published.
