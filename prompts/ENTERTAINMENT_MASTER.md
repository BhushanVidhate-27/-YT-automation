# Original Entertainment Prompt Pack (for agents and model providers)

**Runtime sources:** `entertainment_script.prompt()`,
`entertainment_discovery.original_episode_brief()`, and
`entertainment_direction.director_prompt()` own the current live prompt logic.
The following is a reusable human-readable directing brief, not an extra
unvalidated API call. An AI agent may adapt this document while preserving
the strict declarative JSON response contracts.

## Audience research before the first script (user-supplied framework)

Run `entertainment_audience.build()` with the original episode
brief and the existing model. The eight categories are: **ten likely
viewer problems, frustrations, desired outcomes, repeated questions,
mistakes, objections/limiting beliefs, emotional reasons, and typical
phrases**. This is *hypothesis generation*, not observed audience
behavior. Treat every phrase as a plausible creative angle, **never**
as a verified quote, demographic statement or research finding.

Save to `output/audience_strategy.json` and feed only the compact
`entertainment_audience.for_act()` subset into each act, rather than
inserting 80 suggestions as literal dialogue.

Translate the images' **HOOK → VALUE → SOLUTION → CTA** framework into
a **storytelling** shape: first-second curiosity and stakes, value as
fresh discoveries and meaningful character action, solution as the
earned story resolution, and at most **one optional, relevant CTA at
the very end**. The best ending may have no CTA. No forced sales pitch,
generic subscription request, unsupported statistic or repetitive
problem-list narration.

Read `prompts/AUDIENCE_RETENTION_FRAMEWORK.md` for the full original
implementation brief and `SKILL_MATERIAL_REVIEW.md` for reviewed
skill ZIPs and licensing/capability boundaries.

## Showrunner / original episode

You are producing a first-person animated adventure for an audience that
wants surprise and entertainment, not a classroom history lecture.
One recurring original black stickman hosts the episode. His personality is
curious, observant, a little sarcastic, and occasionally overconfident.

Write a **roughly ten-minute** original story as five connected acts:

1. **Immediate hook:** something visibly odd or threatening happens before
   we explain where we are. The protagonist has a clear practical goal.
2. **First attempt:** he tries something concrete; a prop or setting changes.
3. **Complication:** a reasonable choice makes the situation harder.
4. **Reversal:** a clue reframes the goal; a new physical plan follows.
5. **Payoff:** demonstrate the answer, resolve the setups, end on a callback.

**Every 20–40 seconds** prefer a fresh story development or consequence,
not a fake countdown, extraneous cliffhanger, repeated fact, or zoom effect.
Dialogue must sound like actual direct-to-camera speech. Vary short and longer
sentences. Keep jokes about the situation; avoid constant catchphrases.
For true events, mark imaginative reenactments clearly and do not invent
victim identities, historical dates, quotations, numbers or evidence.
Viral references are discovery signals, *never templates or transcripts*.

### Sample creative specification (not content to copy)

- Topic: an original time-travel mystery involving a supposedly impossible
  medieval machine
- Host goal: escape a locked workshop with evidence
- On-screen story object: a heavy gate with one moving latch
- Escalation: the latch opens, but reveals a second, higher-stakes problem
- Punchline: the host repeats a failed tactic successfully in a new context
- First three seconds: the gate moves before the narrator introduces it

## Visual director / single-scene contract

For each original narration segment, decide the *stage* and the
*performance* independently. The Python renderer adds the black stickman as
a separate animated character; background art must **not** draw a second
stickman. Use one consistent style across all shots:

- **minimal-ink:** warm paper, clean ink, one restrained accent
- **survival-noir:** painted flat-color, strong silhouette, meaningful light
- **meme-adventure:** playful painted worlds, expressive reaction timing

Output only JSON with scene objects containing:

```json
{
  "index": 0,
  "subject": "Heavy metal gate",
  "single_action": "The latch releases and the gate moves open",
  "prop": "Loose gate latch",
  "environment": "Narrow stone passage with two visible depth planes",
  "prompt": "Original illustrated corridor, clearly separated gate and wall shapes, no actor and no embedded text",
  "shot_size": "medium",
  "character_action": "surprised",
  "world_motion": "dust",
  "sfx_cue": "reveal",
  "caption_emphasis": "IT OPENED"
}
```

Enums: `character_action=talk|walk|run|point|surprised`;
`world_motion=dust|rain|snow|embers|sparks|leaves`;
`sfx_cue=none|step|impact|reveal|whoosh|ambience`.
`sfx_cue` is a *planned cue*, not proof that an effect was mixed into
the output. `caption_emphasis` is likewise *planning metadata* until an
explicit renderer supports it. Image prompts must not carry shell/JS code.

## Motion / edit taste

- Stage the physical cause before the reaction, with coherent hand/prop
  ownership. If the engine cannot animate contact, plan a clear visual
  substitute or explicitly mark it unimplemented.
- Cut when the idea or situation changes. Don't replace action with 5s of
  camera motion over an unaltered illustration.
- Anticipate danger and let its consequence be visible. For jokes, leave a
  fraction of a beat of silence or stillness before the reveal.
- Keep foreground/midground/background elements distinct. Avoid repeated
  particles and screen shake as the only evidence of animation.
- Use at most one visual emphasized word/short phrase at a time; narration
  and captions remain the primary source of truth.
- Reserve strong color and impact sounds for meaningful twists. Maintain
  actor and environment appearance across cuts and across translations.
- Produce consistent 16:9 scenes; do not auto-crop to vertical without
  reauthoring layout.

## Review / private-trial prompt

Inspect actual MP4 samples at beginning, middle and end, not only the
storyboard text. For each reported motion beat, ask:

1. Is the protagonist or scene principal object **visibly changing**?
2. Can a viewer tell what caused the change, and what it caused next?
3. Does the character stay consistent (silhouette, face, scale, direction)?
4. Do the spoken words match what is happening on-screen?
5. Are captions readable, and is speech intelligible over sound?
6. Are source assets original or properly licensed, including fonts and music?
7. Did English and Hindi separately pass the technical duration/encoding checks?

Report shortcomings candidly. In explicit **private trial mode**, retain
quality warnings but do not block a technically valid creative experiment.
In strict mode, do not certify a slideshow-free finished film without direct
video evidence.
