# Production visual providers and YouTube delivery (free-first)

## Verified Drive → uploader handoff

On Nov 23, 2026, the producer finished episode `gha_45241456145_5`; the uploader succeeded in **dry-run** with both `en` and `hi` READY. This does **not** verify YouTube upload authorization or actual upload. Default remains safe: `ENABLE_PRIVATE_UPLOAD=false`, no public publishing.

A manual uploader workflow run can use **Run workflow → upload_private = true**, or set Actions repository variable `ENABLE_PRIVATE_UPLOAD=true` to automatically upload completed episodes **PRIVATE**. It will:
1. Retrieve only folders containing a completed `READY.json` manifest.
2. Look for previous uploaded IDs in Drive and recent YouTube descriptions.
3. Download and size-verify the EN/HI MP4s.
4. Upload each video privately through resumable YouTube API with retry on transient failure.
5. Update Drive state after each language.
6. Verify both remote IDs report **private** before marking `UPLOADED_PRIVATE`.

For the first live test, run manually and check YouTube Studio. It can consume YouTube upload quota. Duplicate protection is best-effort after an interrupted API response; review existing channel uploads if a crash occurs at that point. Never publish an unreviewed video automatically.

## Real free-first visual options

| Tool | Used for | Requires |
|---|---|---|
| Cloudflare Workers AI FLUX.1 Schnell | AI illustrations (default) | Existing Cloudflare secrets; account Neurons limit |
| Wikimedia Commons API | License-screened historical archival images | No API key; attribution required |
| Pexels API | Optional generic landscapes and modern stock photos | `PEXELS_API_KEY` and `ENABLE_STOCK_MEDIA=true` |
| Pixabay API | Optional generic scenery and objects | `PIXABAY_API_KEY` and `ENABLE_STOCK_MEDIA=true` |
| Pillow + FFmpeg | Always-available diagrams, cards, zoom/pan and up to one shot each 8 seconds | Existing Python/FFmpeg |
| HyperFrames | Optional programmable edit renderer (tested 5-second smoke) | Node.js 22; manual renderer input |
| ComfyUI SDXL/FLUX | Optional self-hosted GPU image generation | Secure reachable `COMFYUI_URL` and API-format JSON preset |
| ComfyUI LTX-Video / AnimateDiff | Open-source models to consider later | Dedicated GPU + video graph; **not** included in daily render or validated |

**Not every “open-source” model is free to run on GitHub**: LTX-Video, SDXL and AnimateDiff need separate GPU capacity and downloaded model weights. The shipped ComfyUI adapter is image-only, using an explicitly supplied API-format graph and `SaveImage` output. No new paid API is needed for default production.

For an optional ComfyUI runner: set `IMAGE_PROVIDER=comfyui` (or `hybrid` to fall back to Cloudflare), `COMFYUI_URL`, `COMFYUI_WORKFLOW_JSON` and optional `COMFYUI_API_TOKEN`. Export an API-format workflow containing placeholder `__DOCUMENTARY_PROMPT__`, optionally `__DOCUMENTARY_SEED__`. Do not expose an unauthenticated ComfyUI instance publicly. These settings are **not enabled** in GitHub Actions by default.

## Important quality limitation

`shot_density.py` splits long narration scenes into camera beats up to 8 seconds; this increases **cuts**, not genuinely new image content. It does not automatically turn 30 static illustrations into 100 distinct animated artworks. Historical maps, moving character layers, true video models, and exact Hindi word-level subtitle timing remain future work.

Media search is called only after image quota exhaustion; licenses and provenance are preserved in `media_credits.json`. Stock photos may be visually inappropriate for specific historical claims. Do not present them as period footage or historical evidence. For Pexels/Pixabay licenses, review current provider terms, model/property releases and required restrictions before distribution.

## Recommended order

1. Review and merge PR after CI passes.
2. On Actions run **Google Drive to YouTube uploader** with `upload_private=true`, verify the two new videos are PRIVATE.
3. Keep `ENABLE_DAILY_PRODUCTION=false` until you have reviewed and accepted the full render.
4. Manually run the documentary with FFmpeg to check the new 8-second cut plan.
5. Add Pexels/Pixabay keys only if useful; no keys are required for Wikimedia, Cloudflare fallback or procedural visuals.

Reference projects: [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) (Pexels/Pixabay/stock mix) and [OpenVideoStudio](https://github.com/mne03005-png/OpenVideoStudio) (ComfyUI model/workflow architecture).
