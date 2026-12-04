# Script editor preview

This separate, opt-in path improves script briefs for English/Hindi Shorts and long videos. **It makes no provider calls by default.** It does not change existing workflows, generation settings, captions, asset creation, model preferences, or publishing. Exact script lines are offered in a preview handoff only after independently documented human review.

## What changes compared with the existing path

- The existing Shorts route writes eight shared visual/action beats and has a historical fact-check on the curated factual lane. The opt-in preview makes the promise, actor, action, stakes, scene IDs, and final payoff explicit, then asks a separate editor to read both languages against those same scenes.
- Existing long production already drafts and polishes English by act and separately creates Hindi narration. This preview validates five ordered acts and makes EN/HI meaning and drawing continuity explicit per scene before optional downstream work. Scene counts are an envelope contract, not a runtime predictor.
- The editor uses active spoken clauses, natural Devanagari Hindi rather than rigid translation, first-beat physical causality, visible stakes, and a payoff to the same title promise. In long, give viewers something concrete early. Neither a claimed three-second rule nor a word count guarantees retention.
- The preview freezes the exact approved string for each TTS sentence and caption source. It records scene IDs and hashes the exact draft and source packet. It will not silently revise, retranslate, realign or publish. Source links and source IDs are traceability checks; even passing IDs do not establish truth without independent review.

## Use it without editing Python

After this workflow is present on the default branch, open **Actions → Script editor preview (offline)** and choose `demo`, `writer`, `editor`, or `finalize`. Paste a JSON envelope no larger than 60 KB for non-demo modes. No secrets or raw private material; authorized artifact viewers can see results. The PR check only runs offline fixtures. CLI equivalents:

```sh
python3 script_editor_demo.py
python3 script_editor_preview.py writer path/to/brief-envelope.json
python3 script_editor_preview.py editor path/to/draft-envelope.json
python3 script_editor_preview.py finalize path/to/review-envelope.json
python3 -m unittest discover -s tests -p 'test_script_editor_preview.py' -v
```

1. A writer envelope has `brief` and optionally `variant: "baseline"`; omit it for the new candidate. The writer prompt can be copied into an already authorized free model or handled manually; the workflow does not call one. An original factual brief needs supplied, relevant HTTPS source excerpts, not just a topic or links.
2. An editor envelope has the same `brief` and a writer `draft`. The emitted packet specifies the exact review schema. If a contributor writes the replacement themselves, set `draft.origin: "manual"` and still use the independent review. No API retries are needed. Review notes can direct a later revision; new draft changes invalidate the old review.
3. A finalize envelope has `brief`, `draft`, and `review`. Copy the exact digests and scene IDs from the editor packet. Record `source: "human"` only for an actual independent human review, never a model or fixture. Self-reported approval is not identity authentication. Even approved results are explicitly preview-only.

The [Roman-and-tree fixture](../feedback/script-preview/roman-tree.json) shows an earlier draft that describes a setting and ends on a generic lesson versus an actor-led rope/birdhouse opening and concrete payoff. It is invented training material; scores/decisions do not represent model output, YouTube views, measured retention, or an owner approval.

## Same-model A/B, not a model benchmark

`run_same_model_ab` is injectable for a future verified no-cost provider route. The same exact hashed premise, evidence, language constraints and output shape are sent to A and B. A uses the existing Shorts writing priorities extracted as literals or a representative summary of the long writer (it is **not** a byte-for-byte replay of the long pipeline). B adds the writer guidance and independent editor gate. The same editor reviews both eligible outputs and no variant gets more than one writer call and one editor call. Hard-format failures are reported rather than repaired behind the scenes. If any adapter-reported route or model changes, the comparison aborts. An operator must establish free entitlement before injecting a real route; the code cannot verify billing or make requests itself. Do not infer model quality or audience outcomes from a single prompt comparison. Offline CI only uses mocks and fixtures.

## Training applied

- [University of Texas at Austin Knight Center: Writing for the Ear](https://journalismcourses.org/wp-content/uploads/2020/11/Module_2_Writing_for_the_ear.pdf): one listener and one thought in a speakable line, checked by reading aloud.
- [YouTube Creators: Shorts deep dive](https://blog.youtube/creator-and-artist-stories/youtube-shorts-deep-dive/): use a clear opening and concise mini-story with intrigue and satisfaction.
- [YouTube Help: Audience retention](https://support.google.com/youtube/answer/9314415): use the intro to satisfy the promise of the title and thumbnail. Public guidance, not private analytics.
