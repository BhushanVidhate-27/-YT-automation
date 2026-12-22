# Shorts feedback: an offline tool, not self-training

This tool remembers explicit editorial decisions and uses their structured signals to recommend the next original brief. It needs no API, analytics, paid resources, publishing credentials, or production workflow changes. It does not retrain model weights or edit prompts, source files, or videos by itself.

## Run it from GitHub

After this workflow lands on the default branch, open **Actions → Shorts feedback review (offline) → Run workflow**. Choose a mode:

- **demo:** no payload. Runs the example and attaches three fixture reports.
- **recommend:** paste a JSON envelope shaped like `feedback/shorts/example-recommend.json`. Include `ledger` only if you want to override the repository ledger.
- **record:** paste a JSON envelope shaped like `feedback/shorts/example-record.json`. Output is a proposed ledger, never committed. Include `ledger` to review an unsaved ledger version.
- **evaluate:** paste a JSON envelope shaped like `feedback/shorts/example-evaluate.json` with `baseline`, `candidate` and optional `approval`. Fixture evaluations always stay fixture-only.

For manual input, only the JSON artifact is returned. The payload is limited to 16 KiB and is not printed to the logs. Do not provide credentials, private metrics, or sensitive material: anyone authorized to view the workflow's artifact can read the resulting report. Review and commit a real ledger change separately if desired. No mode launches production or modifies GitHub contents.

## Try it locally

```sh
python3 shorts_feedback.py recommend feedback/shorts/example-recommend.json --ledger feedback/shorts/ledger.json
python3 shorts_feedback.py evaluate feedback/shorts/example-evaluate.json
python3 shorts_feedback.py record feedback/shorts/example-record.json --ledger feedback/shorts/ledger.json > /tmp/shorts-ledger-review.json
python3 -m unittest discover -s tests -p 'test_shorts_feedback.py' -v
```

Use the first command to see why an actor-first Roman-and-tree brief displaces the Pompeii setting-first brief. The record command emits a proposed next ledger without overwriting the saved ledger. To save a real decision, copy the example JSON, use a new ID, set `source` to `owner` only for an actual owner decision or `owner_decision_reviewer_interpretation` when annotating such a decision, then review and commit the output to `feedback/shorts/ledger.json`. Free-text notes are stored for review; they are never executed or injected into a production prompt. Use `fixture` for examples.

`recommend` takes the language (`en` or `hi`), reference key, and candidate briefs with explicit features and guard flags. Exact references count twice; `all` reference records count once; other languages/references are excluded unless `language` is `any`. Each recorded preference adds weight, each avoid signal subtracts weight, and ties are resolved by candidate ID. A decision may record both what to keep and what to avoid, even when the overall cut is rejected. Original scripts/assets and no false claims are hard annotation gates, not assertions of verified fact checking. The report selects the most favored eligible brief and cites contributing feedback IDs. If nothing qualifies it returns no suggestion.

`evaluate` requires the same case IDs and three human ratings on the baseline and proposed revision: reference fit, visual storytelling, and clarity. At least three cases, an overall gain, zero rating regressions, and every candidate guard passing are required to ask for approval. Use independently rated holdout cases for any real decision. An optional approval object with a unique `id` and an `approved` or `rejected` decision records the review outcome, not a release or authenticated owner authorization. Nothing is applied even when approved. Fixture scores only verify the loop behaves as intended, not that the video performed better or that the owner approved it.

The seed records an actual rejected cut. Specific editorial explanations are reviewer interpretation, not quoted user statements. DEMO evaluations and the example approval event are synthetic and are explicitly labeled. No YouTube outcome, audience metric, upload, or real approval is inferred from the reference clip.
