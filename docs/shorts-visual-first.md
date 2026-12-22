# Visual-first Shorts pilot (English and Hindi)

## Research and limits

- [YouTube Shorts discovery](https://support.google.com/youtube/answer/11914225?hl=en) describes viewer choice, average view duration and average percentage viewed as signals, with topic interest, competition and seasonality also affecting reach. It specifies no minimum posting cadence.
- [YouTube retention guidance](https://support.google.com/youtube/answer/9314415?hl=en) suggests bringing compelling moments forward and inspecting dips. A dip is a place to investigate, not proof of a cause. YouTube's standard key-moment labels may not be shown on a brief Short; use a readable retention curve when available.
- [YouTube Shorts analytics](https://support.google.com/youtube/answer/12942217?hl=en) and [TeamYouTube's view-count explanation](https://support.google.com/youtube/thread/333869549?hl=en&msgid=368648472) distinguish engaged views from starts/replays. Don't substitute public views for Stayed to watch or retention.
- [vidIQ's case studies](https://youtu.be/fEeZhVkvywI) suggest changing the first visible action, opening with stakes a newcomer understands and cutting once the story pays off. [Kreator Iyan's workflow](https://youtu.be/rq1jsPjFtnY?t=292) suggests writing several hooks once the payoff is known. These are creative hypotheses, not platform rules. No view-jail thresholds, fixed upload gaps, viral-score targets or scheduling changes are implemented.

## What changes

New Ancient Everyday Life Shorts get three bilingual first-beat alternatives in the **existing writer request**: an odd visual, a problem in progress and an unexpected choice. The writer chooses an angle. The planner checks all three are genuinely distinct as text, installs only the selected opening and passes the actual story through the existing historical review, asking it to check the promise against the body and payoff. Beat eight should close the story without an outro or CTA. The art style, beat timing, model/provider calls, upload and scheduling rules are unchanged. Saved pre-change plans continue to work; new plans carry a version, selected angle and beat hash so recovery detects changed beats.

Neither the schema nor the fact-check pass proves frame clarity. Review an authorized private preview with sound off: check frame one for a readable object/action, then check narration against the image and see whether the final image delivers the promise. Do not cut measured TTS or captions to hit a timing target.

## Manual measurement

Pick one opening approach and keep the topic lane, style, cadence and approximate duration comparable. Compare on the **same channel and language**, at the **same post-publication age**, using the same fixed window (for example, first 48h) and surface. Do not infer lift from one clip. The local helper needs no authentication and does not fetch analytics or change schedules.

Run `python shorts_visual_first.py observations.json` with a private local file:
- Top-level keys: `trial` (one observation) and `baselines` (list).
- Each observation: `id` (11-character video ID), `channel`, `language` (`en` or `hi`), `window` (e.g. `first-48h`), `age_hours`, `duration_seconds`, `surface` (`shorts_feed`), `complete` (`true`), `feed_exposures` (Shown in feed), `stayed_to_watch_pct`, and optional `retention_at_3s_pct`. Leave unavailable metrics out; enter early retention only if the same filter and measurement are available across the set. Do not estimate a value from public views. Keep real observations out of Git.
- Output compares each available metric to its baseline median in percentage points. Minimum three distinct baselines, duration within ten seconds, and 100 shown-in-feed exposures for each included video. These are conservative pilot settings, **not** YouTube thresholds or statistical significance. Mark missing or mismatched data inconclusive; do not change upload cadence based on this tool.

Next review: compare a handful of matched fresh episodes in each language after approval. Higher click/choice with weaker retention suggests the opening got attention but the rest may not have paid it off.
