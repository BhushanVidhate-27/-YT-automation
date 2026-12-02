# Stickman Shorts + Long-Form System Architecture (Quality-First, Monetization-Fast)

## 1) Goal

Build a low-manual-effort YouTube automation system for **2 channels** (English, Hindi) that produces:
- **1 high-quality Short + 1 high-quality long-form video per channel per cycle** (minimum viable cadence), then scales.
- Content users actually want to watch: stickman survival, what-if, psychology, history, relatable comedy, mystery, science, motivation, POV, action/fantasy.
- Original scripts only; no transcript copying; no fake facts; no policy-risk spam.

**Primary objective:** maximize watch-time/retention and monetization speed without sacrificing quality or channel trust.

## 2) Product principles

1. **Quality over volume** - one good video beats five weak ones. Bad videos hurt recommendations.
2. **Original, not copied** - reference videos are research signals only. Scripts, visuals, narration, and edits must be original.
3. **Keyword-driven discovery** - user provides seed keywords/interests; system expands, searches, scores, and drafts.
4. **Channel identity** - each channel has a clear promise, visual bible, voice, pacing, and packaging style.
5. **Measurable loop** - every video feeds analytics back into topic selection, hooks, pacing, thumbnails/titles.
6. **Safe automation** - no secret leaks, no unverified claims presented as fact, no copyright-risk reuse, no deceptive metadata.
7. **Human review only at high-leverage gates** - fact/risk/brand review; everything else automated.

## 3) Channel strategy

| Channel | Language | Core promise | Format mix | Monetization role |
|---|---|---|---|---|
| Channel EN | English | "Smart, addictive stickman stories that make you feel something in under a minute." | Shorts-first, 1 long/week | Broad RPM, global reach, Shorts funnel |
| Channel HI | Hindi | "Dilchasp stickman kahaniyaan - psychology, history, survival, aur relatable life." | Shorts-first, 1 long/week | Fast local audience loyalty, regional scale |

**Packaging rules:**
- Separate brand kit, logo, color accent, voice, thumbnail style, and metadata language per channel.
- Same topic can be adapted, not translated blindly. Hindi scripts should be culturally natural, not literal EN translation.
- Long-form videos expand proven Short topics; Shorts test hooks cheaply.

## 4) Keyword bank (seed discovery input)

User-provided 100-keyword seed bank. Store as `config/keywords/stickman_keywords.yaml` with category, priority, language intent, and enabled flag.

### Category distribution (initial test)

| Category | Share | Priority |
|---|---:|---|
| Survival and apocalypse | 25% | High |
| What-if scenarios | 20% | High |
| Psychology and comparisons | 20% | High |
| History and ancient humans | 15% | High |
| Relatable comedy | 10% | Medium |
| Horror and mysteries | 5% | Medium |
| Science and space | 5% | Medium |
| Motivation and life lessons | Opportunistic | Medium |
| POV and immersive storytelling | Opportunistic | Medium |
| Action and fantasy | Opportunistic | Medium |

### 100 keywords

```yaml
survival_apocalypse:
  - stickman survival
  - stickman zombie apocalypse
  - stickman 100 days survival
  - stickman nuclear apocalypse
  - stickman end of the world
  - stickman stranded on island
  - stickman underground bunker
  - stickman abandoned city
  - stickman extreme survival
  - stickman last human on earth
what_if:
  - stickman what if
  - what if humans never slept
  - what if gravity disappeared
  - what if the sun disappeared
  - what if time stopped
  - what if humans were immortal
  - what if dinosaurs survived
  - what if everyone disappeared
  - what if earth stopped spinning
  - what if you could teleport
history_ancient:
  - stickman history
  - ancient human survival
  - prehistoric human daily life
  - medieval life animation
  - ancient Egyptian life
  - caveman survival animation
  - ancient humans in winter
  - ancient Roman daily life
  - medieval punishments explained
  - history's worst jobs
psychology_behaviour:
  - stickman psychology
  - dark psychology animation
  - human behaviour explained
  - overthinker vs doer
  - fake friend vs real friend
  - introvert vs extrovert
  - human brain tricks
  - psychological facts animation
  - why humans overthink
  - emotional intelligence animation
relatable_comedy:
  - funny stickman animation
  - stickman comedy shorts
  - stickman school life
  - stickman exam memes
  - stickman childhood memories
  - stickman expectation vs reality
  - stickman relatable moments
  - stickman awkward situations
  - stickman funny conversations
  - stickman dark humour
science_space:
  - stickman science facts
  - stickman space animation
  - black hole explained animation
  - human body explained animation
  - evolution explained stickman
  - parallel universe animation
  - time travel explained
  - scary space facts
  - impossible science experiments
  - mind blowing science facts
horror_mysteries:
  - stickman horror stories
  - stickman scary animation
  - stickman backrooms
  - stickman SCP stories
  - stickman urban legends
  - unexplained mysteries animation
  - creepy historical facts
  - disturbing facts animation
  - mysterious disappearances animation
  - stickman nightmare stories
motivation_life:
  - stickman motivation
  - motivation vs discipline
  - discipline vs obsession
  - rich vs poor mindset
  - smart work vs hard work
  - lazy vs productive
  - stickman life lessons
  - stickman self improvement
  - comfort zone animation
  - regret vs failure
pov_storytelling:
  - stickman POV stories
  - POV you are a medieval peasant
  - POV you survived the apocalypse
  - POV you are the last human
  - POV you wake up in the future
  - POV you live in ancient Rome
  - POV you are trapped underground
  - POV you can read minds
  - POV you are born immortal
  - POV you are a prehistoric human
action_fantasy:
  - stickman fight animation
  - stickman superpowers
  - stickman versus giant
  - stickman prison escape
  - stickman battle royale
  - stickman evolution
  - stickman level 1 to 100
  - stickman versus monsters
  - stickman Minecraft animation
  - stickman impossible challenges
```

## 5) High-level architecture

```mermaid
flowchart LR
  A[Keyword Seeds / User Ideas] --> B[Discovery Engine]
  B --> C[Reference Analyzer]
  C --> D[Topic & Hook Scorer]
  D --> E[Original Script Generator]
  E --> F[Storyboard + Visual Planner]
  F --> G[Asset Generation: TTS/Image/Motion]
  G --> H[Edit/Caption/QA]
  H --> I[Packaging: Title/Thumb/Desc/Tags]
  I --> J[Publish Scheduler]
  J --> K[YouTube/Drive/Channel]
  K --> L[Analytics Collector]
  L --> D
  L --> M[Monetization & Strategy Engine]
  M --> A
```

## 6) Core services/modules

### 6.1 Discovery Engine
**Input:** seed keywords, categories, channel language, target format (Short/Long), recency window.  
**Output:** ranked reference candidates.

**Functions:**
- YouTube Data API/search + trend sources.
- Query expansion: keyword -> related queries, "what if", "vs", "POV", "explained", Hindi/English variants.
- Deduplicate by video ID, normalized title, semantic similarity.
- Filter by views, views/day, age, duration, language, policy risk.
- Store raw metadata + discovery reason.

**Filters (initial):**
| Parameter | Value |
|---|---|
| Minimum views | 100,000 |
| Preferred views | 1M+ |
| Upload age | 30 days, fallback 90 days |
| Preferred duration (Shorts discovery) | 15-60s |
| Minimum views/day | 10,000 |
| Preferred views/day | 50,000+ |
| Results per keyword | 20 |
| Duplicate filtering | Enabled |
| Original script generation | Required |

### 6.2 Reference Analyzer (no-copy intelligence)
**Input:** reference video metadata + transcript/captions if available + visual beats.  
**Output:** structured "why it worked" report.

Extract:
- Hook type (question, shock, contrast, POV, countdown, mystery).
- Pace (cuts/min, beat length, payoff timing).
- Emotional driver (fear, curiosity, humor, motivation, awe).
- Structure pattern (setup-conflict-twist-payoff, comparison, list, survival timeline).
- Title/thumbnail pattern.
- Audience comments/themes (optional, moderated).

**Hard rule:** never store or reuse full creator script as output. Store abstract patterns only.

### 6.3 Topic & Hook Scorer
Scores candidate ideas before generation.

`Score = 0.30*Trend + 0.20*AudienceFit + 0.20*RetentionPotential + 0.15*Originality + 0.10*ProductionFeasibility + 0.05*MonetizationFit`

- **Trend:** views/day, freshness, search demand.
- **AudienceFit:** matches channel promise and language.
- **RetentionPotential:** strong hook, clear payoff, curiosity gap.
- **Originality:** far enough from existing catalog and references.
- **ProductionFeasibility:** can be made well with current assets/models.
- **MonetizationFit:** advertiser-safe, evergreen potential, series potential.

### 6.4 Original Script Generator
**Input:** selected idea + reference pattern report + channel voice + fact constraints.  
**Output:** script package.

For Shorts:
- 0-2s hook
- 2-20s escalation
- 20-45s payoff/twist
- end loop/question for comments/replay

For Long-form:
- Hook, setup, 3-5 acts, midpoint twist, payoff, CTA.
- Chapter markers, B-roll/scene plan, retention resets every 20-40s.

**Quality gates:**
- No copied phrasing from references.
- Claim checker for factual/history/science scripts.
- "Boring detector": reject generic intros, slow first 3s, no stakes.
- Language-native writing: Hindi not translated literally.

### 6.5 Storyboard + Visual Planner
Converts script into production-ready scene plan.

Scene schema:
```json
{
  "scene_id": 12,
  "start_s": 18.2,
  "end_s": 23.6,
  "narration": "...",
  "on_screen_text": "...",
  "visual_prompt": "...",
  "camera": "push_in",
  "emotion": "tension",
  "asset_refs": ["stickman_bible_v1", "bg_ruins_03"],
  "sfx": ["wind", "rumble"]
}
```

### 6.6 Asset Generation (quality-first)
- **Voice:** high-quality TTS/voice clone per channel, consistent persona; loudness normalized.
- **Visuals:** stickman character bible + reusable backgrounds/props + motion templates; Azure VM/GPU model for premium scenes.
- **Motion:** limited but expressive animation (pose changes, camera moves, parallax, overlays), not static slideshow unless stylized.
- **Music/SFX:** licensed library only; duck under voice.

### 6.7 Edit, Caption, QA
Automated checks before publish:
- Hook in first 2 seconds.
- Captions readable, safe margins, no spelling errors.
- Audio levels, no clipping, no silence gaps.
- No visual artifacts/watermarks/logo issues.
- Fact/risk flags for sensitive topics.
- Originality/similarity check against recent own videos and reference transcripts.

### 6.8 Packaging & Publish
- Generate 3 title/thumbnail variants; pick best by model, keep alternates.
- Shorts: vertical 9:16, strong first frame, large text.
- Long-form: 16:9, chapters, end screen, pinned comment, description with keywords naturally.
- Schedule by channel best-time + consistency.

### 6.9 Analytics & Monetization Loop
Collect per video: impressions, CTR, view %, avg view duration, rewatches, likes, comments, shares, subs gained, RPM/revenue (when available).

Feed back into:
- Keyword weights
- Hook templates
- Script pacing
- Thumbnail/title patterns
- Topic clusters to double down on

## 7) Data model (minimum)

```text
keywords(id, text, category, priority, language, enabled)
references(id, keyword_id, platform, video_id, title, views, views_per_day, age_days, duration_s, url, harvested_at)
reference_insights(reference_id, hook_type, structure, emotion, pace, title_pattern, visual_pattern, risk_flags)
ideas(id, channel, language, format, seed_keyword, angle, score, status)
scripts(id, idea_id, version, hook, body, cta, fact_check_status, originality_score)
scenes(id, script_id, order, start_s, end_s, narration, prompt, camera, assets)
renders(id, script_id, type, path, qa_status, metrics)
publications(id, render_id, channel, platform_id, title, thumbnail, published_at, status)
analytics(publication_id, snapshot_at, impressions, ctr, avd, retention, likes, comments, shares, subs, rpm)
```

## 8) Monetization architecture (faster)

### Near-term (0-90 days)
- **Shorts consistency:** 1-2 Shorts/day/channel once stable. Consistency beats bursts.
- **Series formats:** "100 Days Survival", "What If", "Overthinker vs Doer", "POV History" - bingeable.
- **Long-form from winners:** convert top 10% Shorts into 6-12 min long-form. Long-form usually monetizes better per watch hour.
- **Community flywheel:** polls, "Part 2?" comments, pinned comment question.

### Mid-term (3-6 months)
- **Watch-time engine:** long-form history/psychology explainers; playlists; end screens.
- **Brand-safe lanes:** avoid risky misinformation/shock gore; protect advertiser suitability.
- **Affiliate/digital products:** templates, wallpapers, story packs, courses later (only if brand fits).
- **Localization:** EN winners adapted to HI and vice versa.

### Metrics that matter
- Shorts: swipe-away rate, 1st 3s hold, replay %, likes/comments per 1k views.
- Long-form: CTR, 30s retention, average % viewed, returning viewers.
- Channel: uploads/week, hit rate, series repeatability, RPM.

## 9) Guardrails

- **Copyright/originality:** no reused footage/scripts; references analyzed abstractly.
- **Fact safety:** history/science claims require source notes or "fictionalized" label.
- **Policy safety:** avoid hateful, violent-gore, sexual, misleading, or dangerous content.
- **Brand safety:** consistent tone per channel; no clickbait that video doesn't pay off.
- **Operational safety:** secrets in env/secret manager; Drive/YouTube scoped tokens; audit logs.

## 10) Recommended implementation plan (practical)

### Phase 1 - MVP (1-2 weeks)
- Keyword config + discovery job.
- Reference analyzer (metadata + transcript pattern extraction).
- Script generator with originality/fact gate.
- One Short template per channel (EN/HI).
- Manual review before publish.

### Phase 2 - Stable production (2-4 weeks)
- Storyboard -> TTS -> stickman render -> captions -> QA.
- Packaging variants (3 titles/thumbnails).
- Scheduler + Drive/YouTube private upload.
- Analytics ingestion.

### Phase 3 - Quality + scale
- Azure VM/GPU model for premium visuals/motion.
- Long-form generator from winning Short clusters.
- A/B packaging tests.
- Auto weight tuning by analytics.

## 11) Immediate next step for this repo

1. Add `config/keywords/stickman_keywords.yaml` with the 100-keyword bank.
2. Add `discovery/keyword_discovery.py` to pull and score reference videos by the filters above.
3. Add `scripts/stickman_script_generator.py` with hook templates and originality checks.
4. Add channel profiles: `config/channels/en.yaml`, `config/channels/hi.yaml`.
5. Wire a "one Short + one Long per channel" manual workflow that runs preflight, generates drafts, runs QA, then requires human publish approval.

**Definition of done for the user's request:**
- EN channel: 1 Short draft + 1 Long draft, QA passed, ready for review/publish.
- HI channel: 1 Short draft + 1 Long draft, QA passed, ready for review/publish.
- No workflow hard-failures; failures become held/deferred with actionable reason.
