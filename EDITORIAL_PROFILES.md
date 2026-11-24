# Editing profiles — production contract for all video renderers

Use `editorial_profiles.py` for geometry, safe typography, subtitle readability,
hard-cut rules and encode flags. This applies to FFmpeg/HyperFrames and any
future renderer including Revideo, Motion Canvas, Remotion, or native I2V.
The deployed documentary workflow is **16:9 only**.

## Horizontal long-form profile (currently active)

- Canvas: 1280x720 draft or 1920x1080 delivery, 24fps (do not conflate this
  output FPS with the number of AI illustrations).
- Keep essential **text** within left/right 10%, top 10%, bottom 15% margins.
  Background artwork may fill the frame. This is a conservative working
  guideline, not a guarantee for every device or YouTube overlay.
- The label box is positioned at x=12-73%, y=60-72% of the frame,
  leaving bottom 15% clear for optional captions and UI.
- Closed captions `.srt` are preferred for long YouTube documentaries;
  optional burned captions use the correct horizontal safe margins.
- Maximum 42 characters per caption line; up to 2 lines; target 20 CPS.
  Reading-rate overruns are **reported**, not silently rewritten with
  deliberately inaccurate timing. Current subtitle timestamps are approximate
  phrase distribution, not word-level forced alignment.
- Hard cuts dominate. Fades are declaratively restricted to chapter changes;
  existing renderers implement direct image cuts. Native J/L edits and
  true xfade+acrossfade are **not implemented**. Do not claim otherwise.
- Every still is cropped to 16:9 before labels are burned, doubled to 2x
  output size for smoother `zoompan`, then camera-eased.
- Output: H.264 High, yuv420p, BT.709 SDR, 24fps default, +faststart.
  After audio mastering, AAC 48kHz stereo. The 720p draft uses CRF23
  / veryfast; 1080p delivery uses CRF20 / medium.
- A title-safe box alone does not prove a good composition. Historical
  subject, text legibility, eye trace and pacing need human review.

## Vertical reference (future work only)

The uploaded screenshot illustrates a 1080x1920 Shorts example with top
controls and bottom buttons that can hide visual content. Conservative
templates: 15% top, 30% bottom, 12% left and 15% right text-safe margins.
Screenshots of an individual UI are references, not immutable platform laws.

DO NOT crop a 16:9 master into a Shorts video and then claim it is safe.
Implement separate generated graphic layouts, captions and safe-zone tests.

## What remains intentionally out of scope

- Authentic environment-object deformation and scene-bound character-to-prop
  contact remain out of scope. The opt-in entertainment pilot **does** have
  procedural 2D stickman eye/limb/voice-energy animation and moving particles;
  this is not full semantic scene animation, phoneme alignment, or native I2V.
  Ordinary zoompan is not I2V.
- Separate multitrack speaker J/L-cuts and audio-ducked visual crossfades.
- Aesthetic decisions automatically certified as Walter Murch's Rule of Six.
- End screens automatically inserted into a 10-minute documentary.
- One shared color LUT: no verified license-safe .cube has been supplied.
- True word-level captions: requires a language-supported aligner.
- Universal platform-safe captions across every device or overlay.

## QA

New unit tests cover safe coordinates, subtitle line limits, edit metadata,
FFmpeg filters and output flags. Existing `production_standards.py` checks
the final H.264/AAC media and now rejects missing SDR tags.

Review and merge via PR only after CI. Run 720p English/Hindi preview before
switching on the scheduled Drive-to-private-YouTube pipeline.
