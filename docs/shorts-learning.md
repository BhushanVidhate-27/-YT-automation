# Shorts experiment observer

This opt-in decision tool uses Thompson sampling over three opener styles: odd visual,
instant problem, or bad choice. It learns from resolved pilot outcomes, not model-weight
updates. It does not change daily runs, episode quotas, release policies, editorial review,
or upload behavior. The attached original pilot is an illustrative Hindi cartoon;
no claim of true history is made. Render with `python shorts_zipper_pilot.py out/road-zipper-hi.mp4`
using FFmpeg, Pillow (with RAQM) and Noto Sans Devanagari Bold. It uses original effects,
no narration or commercial music, so it tests the package, not the hook in isolation.

## Rolling pilot, not an A/B platform test

- Post one deliberately distinct original pilot only after checking the target channel,
  privacy/release approval and duplicate safeguards. Set the actual public timestamp,
  video ID, language, duration, and hook style in the registry after verifying the receipt.
  The registry ships unbound. It cannot act as publishing permission.
- Choose at least three public Shorts on the same channel and in the same language,
  no more than 45 days earlier and within ten seconds. Confirm their format in Studio.
  Don't add private, long-form, mixed language or unrelated baselines. If there aren't
  enough comparable *entertainment* Shorts, collect those first; historical explainers
  are context, not strong evidence of which entertainment hook works.
- Use three full Pacific report days after publication, wait at least three days past
  the window, and require 100 engaged views in each usable video before adjudication.
  Missing, delayed, tiny, or incomparable samples are not losses. Don't compare lifetime
  counts with a fresh pilot. Check views, engaged views, average percentage watched,
  and likes/shares per 100 engaged views.
- A promising pilot needs 20% more engaged views than the matched median with watch
  percentage within 5% and reactions within 20% of the median. Repeat the same hook style
  just once with a different story. A well-observed loss (20% less engagement or 15% lower
  average percentage watched) tries a different style. Neither outcome proves causation.
  To isolate a hook, keep voice, runtime, visuals after the intro, and release context similar.
- Dispatch the observer in test mode for fixture checks. In observe mode it uses an
  owner-approved OAuth token for `yt-analytics.readonly` and `youtube.readonly`, bound
  to the exact channel and only the registered public videos. Supply the Actions secrets
  `YT_EXPERIMENT_CLIENT_ID`, `YT_EXPERIMENT_CLIENT_SECRET`, and `YT_EXPERIMENT_REFRESH_TOKEN`
  through GitHub settings, never in chat, a repo file, or logs. A connector granting those
  scopes does not make its token exportable to the repo. No raw reports are saved or
  printed. A private repo alone is not a reason to circulate raw channel analytics.
  The observer is manual until the first public receipt and verified read access.

Sources: [Thompson sampling tutorial](https://arxiv.org/abs/1707.02038),
[YouTube Analytics channel reports](https://developers.google.com/youtube/analytics/channel_reports),
[YouTube's engaged-view definitions](https://developers.google.com/youtube/analytics/metrics).
