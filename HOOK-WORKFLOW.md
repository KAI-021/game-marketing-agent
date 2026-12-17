# Opening hook workflow

The same topic and hook rules serve Genshin Impact and Identity V. The operator approves a sourced topic, then chooses its primary discussion type: character pulls, version change, story or CG, event rewards, community debate, or other. The type is suggested from the topic and can be corrected manually.

For that type, `hook_patterns.py` supplies one or two **structures**, not fixed copy. One shared model prompt fills each structure from cited posts. A deterministic pass requires English on-screen text (at most 10 words), English voiceover (at most 9 words for three seconds), a first-shot direction, and IDs of supplied posts. An independent model check rejects unsupported claims, fabricated footage, and openings the storyboard cannot answer. The operator selects one opening. The writer must carry its text, voiceover, and citations into the first, exactly three-second shot. Script review still checks the full claim and asset plan.

These patterns are editorial hypotheses. [TikTok's general creative guidance](https://ads.tiktok.com/resources/help/article/creative-best-practices) recommends introducing the content proposition in three seconds and prioritizing a hook in six seconds; it does **not** establish what works best for either game. No pattern is labelled a proven winner without measured, comparable video performance.

An authorized full video can optionally be analyzed in Hook Analyst. The first three seconds are sampled at four frames per second; speech transcription examines up to six seconds; cuts and sparse frames survey up to 180 seconds for pacing and captions. Frame observations cite timestamps. Views and account-average views may be supplied, but are labelled unverified. A local clip or reference link is never claimed to be a proven hit without those independently checked metrics.

Trend Analyst displays only candidates passing the recommendation threshold in its main list. Insufficient-evidence leads are visible under Data health and do not fill empty recommendation slots. A version family occupies one slot and can expose several editorial angles. The app never lowers evidence thresholds to reach eight.

The production step accepts approved source footage and original editorial graphics, generates AI narration and captions, checks visual matching, and allows a human to review and export a 30–60 second MP4 with a production record. Editorial-only exports are labelled as such in their source credits; they do not imply that game footage was available.
