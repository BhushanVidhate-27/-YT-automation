# Script editor preview

This separate, opt-in path improves script briefs for English/Hindi Shorts and long videos. **It makes no provider calls by default.** It does not change existing workflows, generation settings, captions, asset creation, model preferences, or publishing. Exact script lines are offered in a preview handoff only after independently documented human review.

## What changes compared with the existing path

- The existing Shorts route writes eight shared visual/action beats and has a historical fact-check on the curated factual lane. The opt-in preview makes the promise, actor, action, stakes, scene IDs, and final payoff explicit, then asks a separate editor to read both languages against those same scenes.
- Existing long production already drafts and polishes English by act and separately creates Hindi narration. This preview validates five ordered acts and makes EN/HI meaning and drawing continuity explicit per scene before optional downstream work. Scene counts are an envelope contract, not a runtime predictor.
- The editor uses active spoken clauses, natural Devanagari Hindi rather than rigid translation, first-beat physical causality, visible stakes, and a payoff to the same title promise. In long, give viewers something concrete early. Neither a claimed three-second rule nor a word count guarantees retention.
- The preview freezes the exact approved string for each TTS sentence and caption source. It records scene IDs and hashes the exact draft and source packet. It will not silently revise, retranslate, realign or publish. Source links and source IDs are traceability checks; even passing IDs do not establish truth without independent review.

## Entertainment hooks and easy listening

- For a Short, think of two ways to show the same opening beat. Use the one that reads without sound or backstory: an odd image, a problem already happening, or a bad choice. One short spoken line sets the stakes; the next beat shows a small consequence. No requirement to use a question or shock. For long videos, show what the title promised up front, give away one useful piece early, and build from there.
- Use everyday words, one thought per sentence, and no pileups of names, dates or clauses. Let the visual do some of the work. Spoken Hindi should sound like someone telling a friend, not a translation. The editor flags longer sentences by language as a read-aloud cue, not a rewrite, duration estimate, or release gate.
- Entertainment can follow a silly invented rule as long as it stays understandable and causes the ending. Example: “He pulls. The road zips shut.” / “उसने खींचा। सड़क ज़िप की तरह बंद हो गई।” Make pretend obvious at the start. On factual briefs, nothing invented becomes evidence; mixed briefs visibly separate pretend beats from fact.
- References: [YouTube Shorts creator discussion](https://blog.youtube/creator-and-artist-stories/youtube-shorts-deep-dive/), [YouTube guidance on viewer expectations and retention](https://support.google.com/youtube/answer/9314415), and [Knight Center: Writing for the Ear](https://journalismcourses.org/wp-content/uploads/2020/11/Module_2_Writing_for_the_ear.pdf). These are writing heuristics, not a claim the change improves analytics.

## Use it without editing Python

After this workflow is present on the default branch, open **Actions → Script editor preview (offline)** and choose `demo`, `prepare`, `writer`, `editor`, `finalize`, `export`,  `render_audio`, `director`, or `shots`. Paste a JSON envelope no larger than 60 KB for non-demo modes. No secrets or raw private material; authorized artifact viewers can see results. The PR check only runs offline fixtures. CLI equivalents:

```sh
python3 script_editor_demo.py
python3 script_editor_preview.py writer path/to/brief-envelope.json
python3 script_editor_preview.py editor path/to/draft-envelope.json
python3 script_editor_preview.py finalize path/to/review-envelope.json
python3 -m unittest discover -s tests -p 'test_script_editor_preview.py' -v
```

0. Optional `prepare` uses `{brief, reference}` (and an optional explicit `ledger`) to add scoped features learned from the versioned Shorts rejection/approval ledger. For the Roman-and-tree example use `reference: "roman-tree-style"`. It never imports feedback notes into prompts. Reuse the returned `brief` exactly in every subsequent stage.
1. A writer envelope has `brief` and optionally `variant: "baseline"`; omit it for the new candidate. The writer prompt can be copied into an already authorized free model or handled manually; the workflow does not call one. An original factual brief needs supplied, relevant HTTPS source excerpts, not just a topic or links.
2. An editor envelope has the same `brief` and a writer `draft`. The emitted packet specifies the exact review schema. If a contributor writes the replacement themselves, set `draft.origin: "manual"` and still use the independent review. No API retries are needed. Review notes can direct a later revision; new draft changes invalidate the old review.
3. A finalize envelope has `brief`, `draft`, and `review`. Copy the exact digests and scene IDs from the editor packet. Record `source: "human"` only for an actual independent human review, never a model or fixture. Self-reported approval is not identity authentication. Even approved results are explicitly preview-only.

The [Roman-and-tree fixture](../feedback/script-preview/roman-tree.json) shows an earlier draft that describes a setting and ends on a generic lesson versus an actor-led rope/birdhouse opening and concrete payoff. It is invented training material; scores/decisions do not represent model output, YouTube views, measured retention, or an owner approval.

## Before TTS and rendering

Use the same **human-reviewed finalize envelope** with `export` or `render_audio`. Both independently validate the brief and exact review-to-draft hashes and reject model/fixture approvals or later edits. The Shorts export supplies native `title / visual_bible / beats` JSON checked by `shorts_bilingual.validate_script` for each language. The long export supplies an ordered, five-act line manifest. These are preview artifacts, not replacements for current episode locks, evidence checks, or scheduled/public inputs. Exported script lines have no post-editor rewriting.

`render_audio` is an actual isolated preview consumer: local eSpeak NG reads each exact EN/HI line, concatenates the matching WAVs, and writes measured SRT cues plus a hash report for the approved script. It uses the text as UTF-8 stdin, no paid voice or external calls. It is rough read-aloud audio for checking lines and pace, **not** a production narration voice or a generated video. Download the workflow's artifact or run locally:

```sh
python3 script_editor_bridge.py export < reviewed-envelope.json
python3 script_editor_bridge.py render_audio --output audition-preview < reviewed-envelope.json
```

Optional `visual_bible` becomes mandatory for native Shorts export and must be included **before** the independent review. Native export needs the existing Shorts duration-facing script rules (including 14 words maximum per line); shorten an overlong draft and get a fresh review instead of automatically truncating speech.

## Same-model A/B, not a model benchmark

`run_same_model_ab` is injectable for a future verified no-cost provider route. The same exact hashed premise, evidence, language constraints and output shape are sent to A and B. A uses the existing Shorts writing priorities extracted as literals or a representative summary of the long writer (it is **not** a byte-for-byte replay of the long pipeline). B adds the writer guidance and independent editor gate. The same editor reviews both eligible outputs and no variant gets more than one writer call and one editor call. Hard-format failures are reported rather than repaired behind the scenes. If any adapter-reported route or model changes, the comparison aborts. An operator must establish free entitlement before injecting a real route; the code cannot verify billing or make requests itself. Do not infer model quality or audience outcomes from a single prompt comparison. Offline CI only uses mocks and fixtures.

## Training applied

- [University of Texas at Austin Knight Center: Writing for the Ear](https://journalismcourses.org/wp-content/uploads/2020/11/Module_2_Writing_for_the_ear.pdf): one listener and one thought in a speakable line, checked by reading aloud.
- [YouTube Creators: Shorts deep dive](https://blog.youtube/creator-and-artist-stories/youtube-shorts-deep-dive/): use a clear opening and concise mini-story with intrigue and satisfaction.
- [YouTube Help: Audience retention](https://support.google.com/youtube/answer/9314415): use the intro to satisfy the promise of the title and thumbnail. Public guidance, not private analytics.


## Optional grounded dramatization

Use `brief.genre: "grounded_dramatization"` only when a historical explanation needs a clearly fictional hook. Factual-only still rejects invented scenes. A grounded draft starts with a `kind: "dramatized"` beat, uses only the fixed anonymous fictional actors in such beats, and ends with a sourced `kind: "claim"` payoff. Never depict a named historical person delivering invented lines. Staging carries no evidence IDs; every historical assertion goes in a distinct claim beat linked to the supplied source. No generic preamble. The fictional beat label starts on frame zero, and the first sourced line explicitly distinguishes the fictional skit in both languages. For example, the [Cato §139 worked fixture](../feedback/script-preview/cato-sacred-grove.json) uses a fictional worker with an axe, then explains the actual [Roman sacred-grove prescription](https://penelope.uchicago.edu/Thayer/E/Roman/Texts/Cato/De_Agricultura/I%2A.html). The source gives a ritual, not a record of the incident or proof of universal practice.

An independent human editor must explicitly check `fictional_speakers_only`, `visible_bilingual_staging_labels`, and `invented_details_not_presented_as_fact` for the exact draft/evidence pair. The software validates attribution fields, required signals, hashes, labels and review checkboxes, not the truth or visual legibility of prose; a human must check the editor's identity and any eventual video frame. Each invented beat requires a separate persistent on-screen label, “Dramatization” / “काल्पनिक दृश्य”. The offline audition emits a timed `required_on_screen_labels_en.srt` and Hindi equivalent as overlay instructions, separate from exact narration captions. It does not make video or burn overlays. The existing native renderer format cannot carry this contract, so native Shorts export stays disabled for this genre. Do not move these lines into a renderer that drops the overlays. The default demo includes the full bilingual Cato fixture and fixture-only gate report; it is not human approval or a performance trial.


## Advisory spoken-line recurrence check

The optional offline editor report flags high lexical overlap between consecutive lines and repeated clauses within one line, with the language and ordered scene IDs. It normalizes Unicode without dropping Hindi vowel signs, halants or nuktas. Use the warnings to reread the flagged pair out loud and check that each beat adds an action, consequence or idea. Keep intentional callbacks and rhythms when they work. The check does not change scripts or review requirements, block approval or certify fluency when there are no warnings.

This was prompted by one bounded Qwen 4B preview: Hindi lines such as “जब तक वह खामिना नहीं बनता, तब तक वह खामिना नहीं बनता।” were structurally valid but repeated a nonsensical clause. The same trial showed a generic English hook and factual drift: calling a documented Roman prescription a “law” and inserting a statue the notes never mentioned. Those are different problems. Editors must still judge hooks, idiomatic meaning, and claim-by-claim evidence, including any invented details in visuals. The warning is not a fluency score, a facts check, or a model comparison.


## Direct each shot before you render

Use `director` with the same human-reviewed `{brief, draft, review}` plus
`shot_timing: {basis: "planned", language: "hi", scene_ms: {"s01": 2600, ...}}`.
Use each scene ID exactly once. For a timing pass bound to offline read-aloud, set
`basis: "measured"` and include the exact `audition_report` returned by `render_audio`;
fill each duration with its end time minus start time. Do not call a guess audio timing.

Send the director packet to your writer/director. Add its response as `director_plan`
on the same envelope and run `shots`. The result is an ordered shot manifest with
absolute edit times, image directions, visible changes, and mandatory staging labels.
It is not an upload, a generator call, or proof that an illustrated frame matches.
Old preview and daily production modes are unchanged. CLI:
`python script_cinematography.py director plan-input.json` and
`python script_cinematography.py shots plan-with-response.json`.

### Film lessons applied

- **Opening:** A viewer should understand what is odd or going wrong with sound off.
  Show a visual question or expose the problem before the character spots it. The first
  real payoff should answer that same question. See [Hitchcock speaking at AFI](https://www.youtube.com/watch?v=-Xs111uH9ss)
  and [YouTube's Shorts creator conversation](https://blog.youtube/creator-and-artist-stories/youtube-shorts-deep-dive/).
- **Framing and shooting:** Go wide for geography, medium for a gesture, close for a
  decision or clue. Give each shot one focal point and choose the angle, direction of
  light, and negative space on purpose. Keep hands, faces and essential props clear of
  caption space and mobile controls. Keep action direction, eyeline, props and light
  consistent; reset with a wide/diagram before reversing. See [Adobe on composing the frame](https://www.adobe.com/in/creativecloud/roc/blog/photography/secrets-of-photography-composition.html),
  [camera shots](https://www.adobe.com/creativecloud/video/production/cinematography/camera-shots-and-angles.html),
  and [screen direction](https://www.adobe.com/creativecloud/video/discover/what-is-the-180-degree-rule.html).
- **Pacing:** A cut should serve the story, feeling, rhythm, or the viewer's eye.
  An in-frame change can do the job instead. The preview flags missing first-second
  progression and asks for a cut, action, or a purposeful hold beyond 4.5 seconds for
  Shorts and 8 seconds for long form. Those are editable planning guardrails, not
  claims about retention. A named hold is still bounded at twice that budget.
  See [Walter Murch explaining his editing rules](https://www.youtube.com/watch?v=9-6-7bCBlLU).

### Worked opening: The Road Has a Zipper (fiction)

| Time | Shot and what it looks like | Why it changes |
| --- | --- | --- |
| 0.00–0.80 | Detail, locked. Red zipper pull in the middle, over a quiet dark road. A hand yanks it; the teeth start to split. | Show the impossible action first. |
| 0.80–2.30 | Low medium, match the pull. The road parts at the same spot in frame. A cart rolls toward the gap from the left. | Let the viewer see the problem before the driver. |
| 2.30–3.20 | Close on the cart wheel. The wheel drops into the gap and an apple jumps up past it. | Pay off the danger with a visible consequence. |
| 3.20–4.40 | Medium reaction. The stickman freezes and follows the apple with his eyes. Keep the gap on the same side. | Hold for the reaction, then follow the apple. |

This is a director's example, not a replacement render or a change to the existing pilot.


## Render (offline FFmpeg pilot)

The [Render reviewed shot plan](../.github/workflows/script-shot-render.yml)
manual workflow runs on main. It never changes a production checkpoint or uploads
to YouTube. It accepts one trusted artifact in the **same private repository**, named
`shot-render-input`, and returns `shot-render-preview` with the actual MP4 and a
shot-by-shot JSON report. Only use approved local assets and a reviewed script.

```
envelope.json              # approved brief, draft, review, measured shot_timing,
                           # same audition_report, validated director_plan
assets/s01-01.mp4          # first shot of scene s01 (motion footage)
assets/s01-02.png          # second shot of scene s01 (only if no in-frame change)
assets/s02-01.mp4          # continue exactly in approved scene order
audition/narration_hi.wav  # or narration_en.wav, exactly the selected audition
```

Make the narration WAV and timing report with `render_audio`. Build a measured
director plan against that report, and supply the corresponding approved shot assets.
Upload the project directory's contents as the named artifact from your asset
workflow, then pass the numeric run ID to this renderer. Alternatively, run
`python script_shot_render.py project-directory new-output-directory` locally
with FFmpeg, FFprobe and Noto Sans Devanagari installed. No API key is required.

Cuts use frame-rounded absolute boundaries at 24 fps, not independent rounding
per shot. The renderer fits rather than crops source artwork, burns the exact
reviewed captions, and includes any mandatory staging label. Planned in-frame
action requires a motion file; if a motion file ends before its planned cut the
render stops rather than silently freezing or looping it. There is still a visual
review: the renderer verifies timing and asset type, not whether the supplied
footage really shows the approved action. Clips are capped at 160 shots or ten
minutes here; premium provider footage, automatic asset generation, the daily
renderer, and publication all remain independent.
