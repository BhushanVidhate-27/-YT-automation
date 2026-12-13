# Daily Shorts autopilot

GitHub Actions is the scheduler and recovery engine. Enable live production only
after a controlled end-to-end validation on both channels, by setting the
repository Actions variable `SHORTS_AUTOPILOT_ENABLED` to `true`. Without it,
the scheduled workflow will not run a generation or publish job. It targets
06:00 IST; GitHub's scheduler can be delayed.

- English runs first. Hindi can start after English publishes or reaches a
  verified editorial or empty-topic hold without calling the uploader. Unknown failures, quota,
  or missing state stop the sequence rather than trying another account.
- Each language gets at most one same-run recovery after a classified network
  or provider outage, or after only rejected scenes remain. The failed attempt must have skipped the uploader and
  saved its original stage identity. The retry restores that cache and the
  existing Drive plan before continuing; it cannot regenerate without a saved
  identity. Do not manually rerun a job that reached the uploader without
  first checking its public receipt and YouTube inventory.
- Narration timing and factual revisions run before the Drive plan is reserved.
  Approved scenes are locked and saved immediately. Rejected scenes get one fast
  local pass after the first sweep, then at most one checkpointed recovery job.
  Unrecoverable quality issues and quota holds preserve the existing work.
  Topic inventory is curated and finite; an empty lane is reported without
  retrying it or inventing historical claims. No
  backup image provider is used to bypass quota. Final quality checks remain
  required in each language.
- The daily run is only successful when both native job outputs were backed
  by canonical public YouTube receipts. If a hold repeats across days, use the
  run summary to fix the underlying provider, credential, source or quality
  issue. This is not an automatic quota refill or cross-day retry mechanism.
- The manual launchers are available for investigation and human operations.
  Do not add a second daily producer or manually dispatch a parallel catch-up
  while autopilot is active.

## Failure controls

| Failure | Automatic control | When to stop |
|---|---|---|
| Editorial/schema or factual error | Revise candidate, then recheck the source before reservation | Bounded attempts; never invent a claim |
| Voice duration or signal | Try original plain-script prompt once with the same model and voice | Hold required voice if the retry still fails |
| Alignment/transcript | Re-measure the same audio once | Hold if the actual speech or timing remains unverifiable |
| Temporary metadata, voice, or image service error | At most one same-run pre-upload retry from saved work | Unknown errors, credentials and quota never get blind retries |
| Rejected scene | Save the passing scenes, repair rejected ones, then checkpoint | Hold a still-invalid Short; let the independent language continue |
| Provider quota, image budget or access | Save checkpoint and log a stable reason code | No automatic account/provider switch |
| Upload intent or missing receipt | Check the original record and channel inventory | No automatic retry once uploader ran |
| Episode configuration | Inputs applied only to catalog and voice steps; independently tested | Stop incorrect configuration before spending quota |

An unattended run is not guaranteed to publish: an unavailable provider or repeated
quality failure can legitimately hold a lane. Preserve the reason and the last
good checkpoint. Do not count an artifact or a green job as a public upload.
