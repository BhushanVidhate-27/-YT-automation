# Audience and Story-Retention Prompt Guide

This guide adapts the **three user-supplied screenshots** into this
repository's original stickman-entertainment production workflow. It
also selects useful principles from seven user-supplied ZIP skill
archives. The runtime implementation lives in
`entertainment_audience.py`, `entertainment_script.py` and
`entertainment_direction.py`.

## Stage 1: understand the likely viewer (eight dimensions)

Create **ten distinct candidate items** for each dimension. These are
hypotheses to guide scriptwriting—not actual search results, customer
interviews, analytics, or audience quotes:

| Dimension | What the writer should find out |
| --- | --- |
| Common problems | Why viewers struggle to follow the topic or lose interest |
| Frustrations | What feels slow, vague, confusing or disappointing |
| Desired outcomes | The discovery, emotional payoff or useful answer they want |
| Repeated questions | Questions a curious viewer is likely to ask |
| Common mistakes | Errors and misconceptions that make the subject interesting |
| Objections/limiting beliefs | Reasons a viewer might dismiss the premise |
| Emotional reasons | Curiosity, fear, surprise, humor, hope, empathy |
| Audience language | Plausible concise phrases, never presented as real quotes |

Use one compact generative planning call and save the normalized
`audience_strategy.json` with `status=hypotheses_unverified`.
Validated outputs are cached by topic and episode research input. If the
model fails the 10-item schema, record `status=unavailable` and use the
existing creative story plan **without inventing research**. Do not
synthesize fake testimonials to fill the lists.

## Stage 2: convert audience understanding into a story

**HOOK (roughly 0–3 seconds)**

An original immediately visible anomaly, challenge, physical mistake or
surprise. Establish curiosity and stakes without vague clickbait. The
viewer should be able to understand what is happening visually.

**VALUE (the main body)**

Give the viewer a satisfying **experience**: an increasingly interesting
story, a chain of sensible attempts, discoveries, laughs, verified
context where relevant, clear physical action and changing goals.
Make the viewer feel understood by answering their actual story
questions, **not** by repeatedly listing "problems" or selling something.
No empty filler, repeated premises, unrelated stock video or gratuitous
particle-only shots.

**RESOLUTION (the closing story beat)**

Show the earned answer, result or consequence. If the premise is
historical or a true event, distinguish verified facts from imaginative
stickman dramatization. Resolve important setup/payoff loops.

**CTA (optional; one natural next action)**

Do not copy a marketing funnel. A long-form entertaining story can
finish successfully with **no CTA**. When a CTA is appropriate, choose
one action based on the actual viewer benefit:

- Comments: ask one specific, easy-to-answer question about the story.
- Follow: offer a truthful promise of more original stories in this
  genre, not invented publication deadlines.
- Save: only when the episode contains a concrete takeaway worth
  revisiting.
- Share: indicate a natural recipient or reason to send the story.

Don't put a CTA in each act, don't beg for likes, and don't exaggerate
the evidence to make the hook more clickable.

## Stage 3: translate the story into sound-and-picture beats

For every beat, use the established `entertainment_direction` schema:
narration, one visible action, a real prop, stable location, actor
reaction, world motion, shot size and one optional emphasized phrase
(max five words). The **first shot** is a hook, **body shots** deliver
value, and the **final shot** should support the resolution. This is
storyboard metadata, not evidence that the props actually move.

Keep movement legible and motivated. Use wide/medium/detail alternation
only when it advances spatial understanding. If kinetic emphasis helps,
choose a short high-contrast phrase; avoid walls of on-screen text.
Do not claim the current renderer has implemented animated typography,
3D title effects, custom SFX or full contact animation when it has not.

## Stage 4: technical and creative review

Check the script's beginning, middle and end; actual English/Hindi
timing, licensed visuals, sound, readable captions and the final
story payoff. Video previews and audience response are needed to
evaluate retention: a green test is **not proof of more views**.
Manual trial runs can publish privately for evaluation. Strict
scheduled production still uses the separate no-slideshow quality
gate. Keep original assets and legitimate credits.

## Source and capability note

The supplied ZIPs are short prompts from **Claude Video**, an
independent commercial service, and contain no separate license
grant, source rendering engine, models, MP4 samples or automatic access
to the service. This repo copies **none** of their original
`SKILL.md` text or branded advertising. The generic storytelling
ideas are translated into new project-specific instructions.
