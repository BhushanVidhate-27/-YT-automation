# Review of user-provided animation skills — 2026-11-24

Seven ZIP archives were inspected for their actual Markdown contents.
They contain six unique `SKILL.md` documents and a README each;
`claude-video-motion-design.zip` and
`claude-video-motion-design (1).zip` have identical skill content.

The files are primarily *agent instructions for Claude Video*,
not a rendering backend that can be imported as a library. Some direct
users to a commercial remote MCP/API service, without any configured
account, quota, or authorization in our project. None of these ZIPs
includes a separate source license permitting direct redistribution.

| Uploaded archive | Decision | Reason / integration |
| --- | --- | --- |
| `claude-kinetic-typography.zip` | Adapt select ideas | Short text for a reveal; visual hierarchy, rhythmic hold. We already keep `caption_emphasis` as planned metadata; kinetic animation isn't rendered yet. |
| `claude-motion-graphics.zip` | Adapt selectively | Highlight one supported number or story clue at a time; never fabricate stats or imply fake evidence. |
| `claude-video-motion-design.zip` | Adapt | Hook first, one idea per scene, purposeful rhythm, preview and QA before final delivery. No paid Claude Video service integrated. |
| `claude-video-motion-design (1).zip` | Duplicate | Identical contents; do not install twice. |
| `claude-3d-animation (1).zip` | Don't integrate now | 3D product reveal techniques are a poor fit for our consistent 2D stickman and free-first GitHub runner. |
| `claude-after-effects.zip` | Don't integrate now | Requires external proprietary After Effects for actual use, while our renderer is Python/Pillow/FFmpeg. |
| `claude-product-demo-video.zip` | Don't integrate now | Product UI demo and commercial conversion structure do not match original entertainment episodes. |

## Actual adopted flow

User-provided screenshots:

1. **Audience empathy:** ten candidates in each of eight audience categories.
2. **Hook:** immediately visible surprise/obstacle.
3. **Value:** clear, entertaining narrative discovery; not filler.
4. **Resolution:** demonstrate the answer and pay off the setup.
5. **CTA:** one optional next action matching the viewers' likely interest.

Implementation paths:

- `entertainment_audience.py` generates and caches **unverified
  hypotheses**, not actual audience research.
- `entertainment_script.py` uses a compact rotating subset for each
  act. The CTA is not inserted until the final act, and it may be omitted.
- `entertainment_direction.py` gives storyboard beats story-function
  metadata and reserves on-screen text emphasis for key ideas.
- `prompts/AUDIENCE_RETENTION_FRAMEWORK.md` describes the editorial
  approach.

**What is not implemented by this change:** word-level kinetic
typography animation, actual video-driven audience analytics, external
Claude Video service access, Adobe software, 3D title generation, or
a ready-to-render physical prop rig. Do not report any of those as
deployed based on prompt changes alone.

## External link

The Brave `search.brave.com/go/v1#...` URL provided with the
screenshots was an encrypted redirect. It could not be inspected as
a normal destination page; only the user-supplied screenshots and ZIP
content informed these modifications. Request a direct final URL if
the intended website should be evaluated separately.

## Copyright / licensing

Treat user-provided example skill files as study materials. No raw ZIP
materials, sample clips, proprietary scripts, API tokens, fonts or
original `SKILL.md` contents have been copied into this repository.
The code and guidance created here are original, purpose-specific
adaptations of general directing techniques.
