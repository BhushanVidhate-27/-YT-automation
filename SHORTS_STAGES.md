# Shorts staged production

The bilingual workflow runs on demand, or via the explicitly scoped main-branch trigger file `ops/shorts-production-trigger.txt`. Pull requests run offline tests only. No recurring public schedule is enabled by this change.

The existing MODEL_BASE_URL, MODEL_API_KEY, MODEL_NAME configuration is the WusRouter primary. Gemini is a bounded text-only fallback. Supadata supplies timestamped captions; it does not establish visual observations. No new provider is introduced. Vosk remains future work for local speech alignment, not an active dependency.

The same job exposes each production stage and per-stage wall-clock limits. Drive stores SHORTS_PLAN.json before expensive generation; reference IDs and exact normalized topics are reserved across runs with plans. Older episodes without these records cannot be checked for exact topic/reference duplicates. Similar-but-not-identical topics still need semantic review. Same-run recovery restores a GitHub artifact and verifies stage file hashes; if a completed Drive manifest exists, it resumes publication instead of regenerating. A partial GPU stage without a completed checkpoint may need to rerun. A different run does not automatically reuse another run's assets.

Only validated final video files and thumbnails are published. Technical checks are not editorial, factual, rights or visual review. YouTube channel read authentication is not proof of upload authorization; actual public visibility and processing must be verified after upload. The existing upload marker and manifest prevent duplicate upload on same-run resume.

After the first end-to-end verified success, implement date-specific Hindi 07:00 IST / English 20:00 IST publish checkpoints, and an advance preparation schedule (target 05:30 IST). Do not enable the schedule until those gates are verified. Never upload four Shorts per day.
