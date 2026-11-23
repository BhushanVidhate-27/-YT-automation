# Spoken-first documentary scripts and narration — rollout notes

This change is designed for **all TTS and video editors**, rather than just Mercury.
Current provider specifics: Mercury drafts and polishes scripts, Kokoro speaks
English, Edge TTS speaks Hindi, FFmpeg finishes audio; scene timing and caption
files are shared with FFmpeg and HyperFrames.

## Implemented now

| Stage | Behavior |
| --- | --- |
| Script drafting | Five original sections guided by AND → BUT → THEREFORE, concrete opening, simple spoken prose, no generic greeting |
| Separate editorial pass | Five LLM rewrite requests checking AI cliches and that numerical tokens do not change; rejects failures rather than silently inventing facts |
| Audit file | `script_audit.json` records language heuristics and explicitly **not verified historical facts** |
| Text normalization | `script_narration.py` produces distinct `display_text` and `spoken_text` with conservative English units, percentages, currencies, ordinal numbers and years; ambiguous dates are preserved |
| English TTS | Per-scene Kokoro using same voice/speed, measured duration, progress log, SHA-256 scene cache |
| Hindi TTS | Per-scene Edge TTS, measured segment durations (instead of proportional text estimates), consistent voice, SHA-256 scene cache, retries and progress log |
| Audio mastering | Final EN and HI audio decoded, resampled to 48kHz stereo and normalized to project target -14 LUFS / -1.5 dBTP; video stream copied |
| Optional soundtrack | Only when `LICENSED_MUSIC_FILE` points to a trusted file and `MUSIC_LICENSE_CONFIRMED=true`; voice-triggered sidechain compression then final loudness mastering |
| Drive QA | A new READY manifest requires `script_audit.json`, EN/HI text manifests and `audio_master_report.json` alongside previous deliverables |
| Download caching | `actions/cache` saves Hugging Face/Kokoro weight downloads across runners when the cache is available |

## What is **not** implemented or guaranteed

- Automated source-backed historical fact checks and content licensing approval
- WhisperX **word-level** forced alignment. Current SRT is phrase/scene-proportional; measured Hindi segment boundaries are not word timestamps.
- ElevenLabs-specific `previous_text` / `next_text` stitching (not supported by Kokoro or Edge).
- Paid ElevenLabs, Inworld, Cartesia, OpenAI TTS, and Cloud Chirp providers. No new API keys needed.
- Automatically downloaded soundtrack — no permission to use music has been supplied.
- A permanent TTS-cache store. SHA-256 protects local scene files within a runner; the separate GitHub Actions cache saves shared model weights. A stable cross-run TTS cache would need persistent Drive/GitHub storage keyed by the script.

Loudness figures are **project targets**, not formal YouTube platform requirements. The one-pass `loudnorm` filter can produce small deviations; measured results are logged. Review the audio and check for clipping/pumping.

## Configuration

Workflow environment defaults:
- `AUDIO_MASTERING=true`
- `ENGLISH_VOICE=af_heart`
- `ENGLISH_TTS_SPEED=1.0` (allowed 0.7–1.2)
- `HINDI_VOICE=hi-IN-SwaraNeural`
- `HINDI_SPEECH_RATE=+0%` (allowed ±20%)
- `LICENSED_MUSIC_FILE` empty (no music by default)
- `MUSIC_LICENSE_CONFIRMED=false`

No secrets need changing for voice-only processing. To use an original/licensed soundtrack, supply it as a trusted local file in the workflow and provide confirmation of licensing; the repository intentionally does not fetch random music.

## Test sequence

1. Review PR and confirm offline CI checks pass.
2. Run a short preview with `AUDIO_MASTERING=true`, no music.
3. Inspect `script_audit.json`, `narration_plan_en.json`,
   `narration_plan_hi.json`, `audio_master_report.json`.
4. Listen to the full English and Hindi narration; check names and dates for pronunciation.
5. Confirm a fresh episode uploads to Drive and the separate uploader still
   sees it as READY. Keep publication private until quality/copyright review.

Quality rule: do not equate ABT prose, lower cliché count, -14 LUFS, or captions
with guaranteed retention, factual correctness, or original copyright status.
