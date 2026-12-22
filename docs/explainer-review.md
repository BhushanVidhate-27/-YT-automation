# Long explainer review workflow

Regular schedules and publishing are untouched. All outputs from this workflow are private GitHub artifacts, not YouTube uploads.

## Changes

- **Separate choices.** Select `entertainment-explainer` or `ancient-history-explainer`. Both require an explicit topic and a checked evidence brief. `standard` keeps the existing format. An optional VEKSO-inspired profile is available for a full standard preview; it uses original narration only.
- **Tighter scripts.** Compact scripts make one clear promise in 8–12 scenes. Every scene has a concrete visual, narration, and source-note IDs. The source IDs are traceability aids, not proof that the narration is factually correct. The 3–5-minute duration is checked against the actual narration before image generation.
- **Review before spending quota.** Use `opening30` with `english_only` to render a 30-second editorial cut, generating at most three images. Review the MP4 and the actual storyboard. The editable HyperFrames HTML bundle includes the artwork and a separate narration WAV; the preview MP4 is rendered with FFmpeg. It does not claim AI-generated character motion.
- **Approval and reuse.** To create a full compact draft, use the successful opening run's ID as `approved_opening_run_id` and repeat the exact topic, lane and source brief. It reuses the checkpointed script, approved opening assets and available voice cache; it refuses to silently generate a different script.
- **Frame review.** Unusually wide or tall artwork is protected from camera cropping; the downloadable review sheet shows framed scenes against narration and flags possible repeated images.
- **Bounded installs.** Media, narration, and Python setup have separate time limits so an install failure can be located.

`source_brief` is a JSON list of 2–12 checked notes, each with string fields `id`, `url` (HTTPS), and `fact`. An editor should verify the source notes and opening before approving.

The first pilot uses the existing licensed/free tools. No Vsub or paid model integration, full-format migration, new schedule, or auto-publishing is part of this change.
