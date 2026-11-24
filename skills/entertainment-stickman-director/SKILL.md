---
name: entertainment-stickman-director
description: "Direct original first-person English/Hindi stickman mystery, survival and comedy episodes for this repository's narration-first Python/FFmpeg pipeline."
---

# Stickman Entertainment Director — project-local skill

This is an **original adaptation**, not a copy of either upstream Skill. The
implementation is `entertainment_direction.py`, `speech_actor.py`,
`animated_environment.py`, and `documentary_v2.py`. Read these sources and
`AGENTS.md` before changing episode behavior.

## Mission

Make a story that a curious, quick-witted stickman **lives through**, rather
than a lecturer reading over a slideshow. A first-person black stickman
directly engages the viewer; the world has obstacles, physical objects,
reversals and emotional/comedic responses. Maintain clear spatial continuity.
A scene must have a narrative purpose, a visible before/after change, and an
action the installed renderer can actually perform. If an intended contact,
walk-cycle, prop movement or lip-sync operation is not implemented, describe
the limitation rather than marking it as animated.

## Audience empathy, hook, value and payoff (implemented)

Start from the user-provided audience framework in
`prompts/AUDIENCE_RETENTION_FRAMEWORK.md` and its implementation in
`entertainment_audience.py`. For each episode, the model hypothesizes
ten distinct audience concerns, frustrations, desired outcomes, repeated
questions, mistakes, objections, emotional drivers and likely phrases.
These are **unverified creative hypotheses**, not measured audience
analytics or customer quotations. Fail openly rather than invent
evidence, and cache validated episode profiles.

For the five-act script, pass two fresh items from each dimension to
each act instead of dumping all eighty into every prompt. Give the
viewer a visible 0–3s **HOOK**, then meaningful story **VALUE** through
causal discoveries, an earned **RESOLUTION** and at most **ONE optional
CTA** at the very end. An enjoyable fictional adventure is not a sales
funnel; do not force advice or a subscription appeal. Comments should
ask a real question; follows should promise only what the channel
actually offers; saves/shares require real reasons.

User-supplied animation/marketing skills were reviewed in
`SKILL_MATERIAL_REVIEW.md`. They do **not** provide a free standalone
renderer or a license to redistribute their full original instructions.
Only appropriate general pacing, readable emphasis and sound-taste
principles inform our original prompt logic.

## Choose one visual treatment for the entire episode

- **minimal-ink**: crisp irregular dark outlines on warm off-white with
  a single subtle color accent; small, intentional ink drawings, clean
  evidence/reveal compositions, uncluttered text space
- **survival-noir**: ink-outlined painted environments, purposeful pools of
  shadow, readable light/dark staging, an alert danger accent, visible physical
  stakes rather than empty darkness
- **meme-adventure**: expressive character reactions, bold but consistent
  shapes, gently painted landscapes, comedic posing and rhythm; no meme
  screenshots or lifted characters

`auto` selects a genre-sensitive profile. An explicit selected style wins.
Only the environment is image-generated; the black actor is inserted and
animated by code. Do not generate another stickman in the background artwork.
Never change cast/style halfway through the episode.

## One scene contract

For each narrated segment, provide: one physical subject, one visible
cause-and-effect action, a stage with separate spatial layers and interactable
props, the narrator's action in {talk, walk, run, point, surprised}, one
ambient world motion in {dust, rain, snow, embers, sparks, leaves}, shot size,
and optional short text emphasis plus a **planned** (not automatically mixed)
sound cue. All of these are data, not executable code.

The current renderer can animate eyes, limbs, speech-amplitude-driven mouth,
weather/particles and camera treatment. It **cannot claim** phoneme-perfect
sync, arbitrary IK contact, full scene deformation, or licensed SFX playback.
Do not write instructions that assume those capabilities exist.

## Directing and taste

1. Begin with a visible contradiction or consequence in roughly three seconds;
   don't start with greetings, branding, or a generic montage.
2. Build causal beats: goal → attempt → complication → new attempt → earned
   outcome. Setups matter more than random effects.
3. One dominant focal point at a time. Use wide to establish, medium to
   execute, close/detail to reveal a clue, and restore geography after cuts.
4. Pose anticipation before movement; show contact or an understandable
   consequence after movement. Maintain object ownership and screen direction.
5. Vary intensity intentionally: curiosity, escalation, action, reaction,
   and a short readable rest before the next escalation. Avoid constant zooms.
6. Use restrained kinetic on-screen words only to clarify a turning point;
   never render typography inside AI-generated pictures.
7. Sound should reinforce real events: quiet tension, spatial atmosphere,
   a meaningful impact or comedic beat. No copyrighted reference soundtracks.
8. English/Hindi narration is generated and measured in **this pipeline**.
   Never require the user to manually supply an ElevenLabs MP3; preserve
   each language's actual audio timings, captions and independent output.
9. Technical success is separate from artistic approval. Trial mode may
   hand off technically valid but imperfect MP4s **PRIVATE**; strict mode
   rejects unverified no-slideshow work.
10. Don't clone example movies, reference voice performances, proprietary
    prompts, other creators' stories, or commercial assets.

## When asked to improve the video

Study the latest `shot_plan_en.json`, `shot_plan_hi.json`,
`animation_evidence.json`, `quality_report.json` and any available
low-res preview. Fix one specific sequence or code deficiency, run
`python -m unittest discover -s tests -v`, render a small trial with
FFmpeg, and verify both timing and actual on-screen change. A code-only
change and a green CI check are not a 10-minute aesthetic review.

## Existing safety/delivery contract

**Do not replace** the Google Drive READY.json uploader or the
Drive-to-YouTube workflow. Never make trial videos public automatically.
Do not set `ENABLE_PRIVATE_UPLOAD=true` without an explicit request and
successful credential configuration. Keep generated evidence and review
artifacts; maintain an attributed asset manifest and no secret leakage.

## Where the concepts came from

- [Stickman Video Director](https://github.com/kaomei/stickman-video-director)
  — MIT license; we adapted general B1 (minimal ink), B4 (survival story
  escalation), and B6 (character continuity and causal acting) principles.
  Its approved reference samples and its exact examples are *not* bundled.
- [Motion Graphics Skill](https://github.com/mattypark/Motion-graphics-skill)
  — general direction concepts studied, including purposeful cuts, measured
  audio timing, readable kinetic emphasis and preview-first QA. As inspected,
  it does not publish an explicit reusable license and its README reserves
  rights; no skill text/scripts/media were copied into this repository.

The prompts and Python code in this repository are original project work,
not a distributed copy or installed version of either upstream skill.
