# Video editor agent and provider map

## Active stack

| Production stage | Active provider / model | Job |
| --- | --- | --- |
| Script, Hindi translation, character bible and visual storyboard | WusRouter / `MODEL_NAME` (tested with `mercury-2.5`) | Returns JSON only |
| Editor agent | Same WusRouter text model | Normalized shot list, camera selection, short editorial labels |
| Image illustration | Cloudflare Workers AI / `@cf/black-forest-labs/flux-1-schnell` | Painted historical frames |
| Quota-limited fallback | Local Pillow-generated documentary graphic cards | Runs without image generation; NOT equivalent to full animation |
| English voice | Kokoro / `af_heart` | English spoken narration |
| Hindi voice | Edge TTS / `hi-IN-SwaraNeural` | Hindi narration; online and unofficial |
| Video rendering | FFmpeg + Pillow | Motion zoom/pan, labels, scene-length matching |
| Orchestration | GitHub Actions | Manual preview; not publishing |

## Editor agent API contract

`video_editor_agent.plan_edit` asks the language model for declarative JSON for every scene:

- `shot_type`: `illustration | timeline | map | chapter | detail`
- `camera`: `push_in | pull_out | pan_left | pan_right | hold`
- `transition`: `cut | fade`
- `overlay_type`: `none | date | location | chapter`
- `overlay_text`: short label

The renderer currently ACTS on **camera** and **overlay** choices. Shot type and transition are metadata for a future specialized renderer (e.g. Remotion). The agent does not execute programs or accept arbitrary FFmpeg commands. No actual geographic map renderer or character animation exists yet.

## Reference projects (providers from their respective public README files)

- [MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo): script adapters for Kimi, OpenAI, Claude, Gemini, DeepSeek, Qwen, Azure, xAI, MiniMax and others; media from Pexels, Pixabay and Coverr; optional video generation via MiniMax, Seedance, Wan and multiple paid provider adapters; TTS including Edge, Kokoro, ElevenLabs, Azure, Fish Audio and others; FFmpeg-based render.
- [ai-documentary-pipeline](https://github.com/mhuangfx/ai-documentary-pipeline): local narrator TTS; NASA/ESA archive footage, local video generation and programmatic charts; timing with Whisper; some specific tuned prompts, voice, host and paid adapters withheld in public snapshot.
- [ai-video-studio](https://github.com/MaxSaiets/ai-video-studio): OpenAI/Together for scripts, Replicate for media / optional TTS, ElevenLabs or Google TTS, faster-whisper, ChromaDB for RAG, MoviePy/FFmpeg, Postgres/Firebase/Supabase.
- [OpenVideoStudio](https://github.com/mne03005-png/OpenVideoStudio): Ollama text generation; ComfyUI with SDXL and LTX-Video; Edge TTS; FFmpeg. This project's README says its OpenAI-compatible provider is not yet shipped and timeline GUI is roadmap, not current feature.

These are **model/provider families and integration options**, not a claim that the projects use one particular model version or that any paid API is free.

## Important work remaining

1. Validate the full bilingual render through a live GitHub Actions workflow and fix provider/API incompatibilities.
2. Render meaningful historical maps and reusable 2D character motion; do not confuse scene labels with animated maps.
3. Add forced alignment for Hindi (current per-scene timing uses approximate character-weighted distribution).
4. Ground historical facts in sources and review licensing before enabling publishing.
5. Add persistent checkpoints to Google Drive; runner-local files do not survive new jobs without persisted artifacts.
