# Documentary director upgrade — verify real visual quality before auto-upload

This branch builds on the existing `automation/kaggle-image-to-video` code.
It does not replace the Drive → PRIVATE YouTube workflow.

## What is improved

1. **Narrative continuity:** Mercury receives the five-act documentary goal,
   original research angle (not proof), and bounded literal narration from
   **all earlier acts**. Act 5 must close the question opened in Act 1.
2. **Storyboard:** Every scene is prompted with its own narration plus
   neighboring beats, an on-screen subject, one depictable physical action,
   recognizable setting, layered composition, camera distance, historical
   caution, and recurring visual motifs.
3. **Actual edit planning:** Mercury gets subject, action, shot size, kind,
   composition and neighboring lines. Earlier code sent only the first 160
   characters of a style-block-heavy prompt, effectively omitting most action.
   A missing decision causes an error rather than a bogus generic zoom.
4. **Input-sensitive caches:** A different history topic, prior act,
   source scene or image prompt forces regeneration. AI illustrations carry
   prompt-based provenance; previous procedural cards cannot masquerade as
   newly generated imagery.
5. **Source mix:** `visual_source_report.json` records genuine generated art,
   properly credited images and plain fallback cards. This is a mechanical
   source measure, *not* an AI judge of aesthetics.

## Never upload a 90%-text-card episode

The **daily** workflow now has `REQUIRE_VISUAL_SOURCE_GATE=true` and
`MAX_PROCEDURAL_FRACTION=0.40`. If more than 40% of scenes need plain local
fallback cards, the run stops before expensive video rendering and before
Drive READY/YouTube upload. You will see the count and reasons in Actions.

The **preview** workflow leaves this gate off, so diagnostics can still run,
with `visual_source_report.json` in its artifacts.

This is a deliberately strict minimum. It does not certify factual
correctness, artistic quality, historical likeness, licensing or authentic
character animation. A 24-FPS Ken Burns MP4 is **not** 24 distinct drawings
per second.

## Correct testing order

- Merge the PR into main only after offline CI passes.
- Run **Illustrated history documentary (preview)** on main with
  `provider_check=true`; inspect `provider-preflight`. `configured` or
  `video_candidates` DO NOT mean a provider can successfully generate video.
- Run a **one-minute** 720p / FFmpeg preview with Kaggle motion off. Examine
  the art, subtitle timing, `visual_source_report.json`, and audio before
  paying for or exhausting GPU motion.
- To attempt true motion, set a genuine `KAGGLE_API_TOKEN` secret and
  `KAGGLE_NOTEBOOK_OWNER` repository variable; manually run the
  `kaggle_motion=true` one-minute preview. Only an exported, probed clip
  proves access. The private Kaggle notebook may fail on dependencies,
  unavailable GPU, quotas or model weights; it must never silently be
  described as successful motion.
- When the preview passes visually, run **Daily documentary production to
  Drive** (FFmpeg, 720p) and confirm Drive READY plus two PRIVATE YouTube
  videos. The daily workflow and YouTube uploader are distinct jobs.
- Do not enable PUBLIC publication without reviewing historical claims,
  captions, music, images, thumbnail and licensing.

## Provider facts

- WusRouter/Mercury provides script and directing instructions only unless
  the particular model endpoint explicitly supports and successfully produces
  video media. A listed text-model ID proves neither video generation nor
  free inference.
- Cloudflare FLUX produces still images subject to access and quota.
- Kaggle GPU motion is OPTIONAL and has not been verified by the successful
  earlier one-minute preview; its log reported skipped motion.
- Zernio's ChatGPT connection is separate from a `ZERNIO_API_KEY` GitHub
  secret. A connected social account here does not automatically authorize
  GitHub Actions.

This workflow favors **no upload over a low-quality automated upload**.
