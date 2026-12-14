# Script guide (daily script task)

Write new scripts into `queue/` as JSON files named `NNN-short-slug.json` (continue the numbering).
Check `history.json`, `queue/` (including `queue/hold/`) and `queue/done/` so no topic repeats.

## The brand: crazy What Ifs, real science, sarcastic narrator
- Look: a map-and-diagram documentary explainer. Satellite maps, cross-sections, flat diagrams.
  No characters.
- Narrator: smart, dry and sarcastic. Each scene teaches one real fact (a number, place or
  mechanism) and lands one short joke. Informative first, funny second. Clean: no swearing,
  no politics, no jokes about real people.
- Topics: crazy premises (aliens invade, the Moon vanishes, oceans drain, Earth stops, a
  black hole visits), told with real physics and biology.
- Length: ~120 words, 8 scenes, 40-50 seconds.

## Script shape (8 scenes)
1. Hook: the What If plus a sarcastic jab. No greeting.
2-7. Escalating beats: one real fact + one dry joke each.
8. A twist (a true fact nobody expects), a callback to the opening, then "Follow for more."

## JSON format
{"topic": "...", "title": "What If ...? (< 70 chars)",
 "description": "2 sentences. Visuals and voice are AI-generated.",
 "hashtags": ["shorts", "whatif", ...5-8 total],
 "hook_text": "2-4 punchy words shown huge in yellow for the first seconds, e.g. ALIENS. TOMORROW.",
 "headline": "under 40 chars, 1-2 words in *stars*, e.g. What if *aliens* invaded?",
 "scenes": [8 x {"narration": "...", "visual": "...", "stock_query": "2-3 word Pexels search",
                 "keywords": ["1-2 exact words from narration to flash orange"]}]}

## Rules
- visual: one satellite map, globe, cross-section or flat diagram that explains that scene's
  fact. Describe shapes, arrows, highlighted regions and zoom. Never text, labels, numbers or people.
- Facts must be accurate; hedge with "scientists think" when uncertain.
- No medical or financial advice, no real living people, no gore.
