# Live Shorts pilot
The bilingual workflow runs manually and on main changes to its workflow definition only. This targeted push trigger enables the initial live pilot; it does not schedule daily publication.
The prebuilt Kaggle 2.2.5 CLI is retained. All output is Drive preview only.
Research is fail-closed: public discovery/transcript access can be blocked. If that happens, an operator can supply authorized timestamped captions in shorts_reference_inputs.json (array of objects with channel, id, title, transcript; transcript rows contain text, start, duration). Channel must match shorts_channels.json. Do not invent transcript text or bypass access restrictions.
A successful CI check is not a live render or editorial approval. Review both final videos for factual accuracy, generated action, continuity and captions before publishing.
