# Mechanism-first Shorts trial

The previous long-form renderer could not act out arbitrary story actions. It drew an opaque generic background over generated art. This separate experimental workflow uses a reviewed visual grammar, not a generic animated stage, and does not generate invisible artwork.

First episode: Pythagorean cup. Sources: university physics demonstrations in episodes/siphon-cup.json. Nine beats: hook, normal filling, cutaway, threshold, siphon priming, drain, air break, comparison and payoff. The moving liquid and tube state are original diagrammatic animation (not a quantitative CFD simulation). Kokoro voices every beat independently, and each beat's animation and captions use the measured sample count, quantized to exact video frames. The output is native 720×1280, 24 fps, H.264 High BT.709, AAC, with a 24–59.5 second duration gate. No LLM calls, image API, GPU, or paid renderer.

Run **Run me — Shorts** manually on main. It uses the existing preinstalled runtime and Drive configuration; creates a short_preview_<run-id> folder and never writes a READY.json manifest, preventing the long-form YouTube uploader from consuming an unreviewed preview. The first trial is English only; long-form remains unchanged. This is a fixed researched pilot, not a general viral discovery engine. Add more reviewed mechanism templates and visual state tests before enabling automated topic selection, Hindi, or private YouTube uploads. Do not use arbitrary generated narration for unsupported visual actions.

Offline CI encodes a real miniature portrait clip with synthetic audio to verify timing and tags. Live Kokoro, full-resolution rendering and actual artistic review require a production preview run.
