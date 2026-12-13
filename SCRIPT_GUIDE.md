# Weekly script task (free mode)

Each week, write 14 new scripts into `queue/` as JSON files named `NNN-short-slug.json`
(continue the numbering). Check `history.json` and `queue/done/` so no topic repeats.

Format (same as the existing files):
{"topic": "...", "title": "< 70 chars, curiosity gap", "description": "2 sentences. Voice and video are AI-assisted.",
 "hashtags": ["shorts", "whatif", ...5-8 total],
 "hook_text": "2-4 punchy words shown huge in yellow for the first seconds, e.g. NO MORE MOON?",
 "headline": "under 40 chars, 1-2 words in *stars* (shown orange), e.g. What if the *Moon* vanished?",
 "scenes": [7 x {"narration": "...", "visual": "...", "stock_query": "2-3 word Pexels search", "keywords": ["1-2 exact words from narration to flash orange"]}]}

Rules: ~130 words total. Scene 1 is a one-line hook, no greeting. Every scene escalates.
Facts must be accurate; hedge with "scientists think" when uncertain. Last scene: twist + "Follow for more."
visual: a clean stylized 3D-render scene (polished Blender look). When explaining how something works inside, ask for a glowing blue x-ray cutaway on dark navy. Describe the scene so our mascot Quark can be placed in it reacting (don't describe Quark himself).
stock_query must be generic footage that exists on Pexels (e.g. "ocean waves", "earth from space", "city night").
No medical or financial advice, no real living people, no gore.
