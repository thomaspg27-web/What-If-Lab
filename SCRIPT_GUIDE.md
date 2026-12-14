# Script guide (daily script task)

Write new scripts into `queue/` as JSON files named `NNN-short-slug.json` (continue the numbering).
Check `history.json`, `queue/` (including `queue/hold/`) and `queue/done/` so no topic repeats.

## The brand: crazy What Ifs, real science, sarcastic narrator
- Look: FAST satellite world-map explainer. The camera flies place to place, countries light
  up, a caps label and a picture card pop in. No characters.
- Narrator: smart, dry and sarcastic. Each scene teaches one real fact (a number, place or
  mechanism) and lands one short joke. Informative first, funny second. Clean: no swearing,
  no politics, no jokes about real people.
- Topics: crazy premises (aliens invade, the Moon vanishes, oceans drain, Earth stops, a
  black hole visits), told with real physics and biology.
- Length: ~135 words, 13 scenes of ONE sentence each (~3 s), 45-55 seconds.

## Script shape (13 scenes)
1. Hook: the What If plus a sarcastic jab. No greeting.
2-12. Escalating beats: one real fact + one dry joke, split over short scenes. Visit real places.
13. A twist (a true fact nobody expects), a callback to the opening, then "Follow for more."

## JSON format
{"topic": "...", "title": "What If ...? (< 70 chars)",
 "description": "2 sentences. Visuals and voice are AI-generated.",
 "hashtags": ["shorts", "whatif", ...5-8 total],
 "hook_text": "2-4 punchy words shown huge in yellow for the first seconds, e.g. ALIENS. TOMORROW.",
 "headline": "under 40 chars, 1-2 words in *stars*, e.g. What if *aliens* invaded?",
 "scenes": [13 x {"narration": "one sentence", "visual": "satellite map",
                  "map": {"focus": "real country / continent / ocean / World",
                          "highlight": ["0-4 real country names, e.g. United States of America"],
                          "color": "purple|red|orange|green|blue|yellow"},
                  "label": "1-3 CAPS words, e.g. 71% WATER",
                  "card": "picture prompt for about every other scene (photo-real, no text, no real people), else empty",
                  "keywords": ["1-2 exact words from narration to flash yellow"]}]}

See queue/000-aliens-invade.json for a full example.

## Rules
- Move to a new place most scenes so the camera keeps flying. Use real country names.
- Facts must be accurate; hedge with "scientists think" when uncertain.
- No medical or financial advice, no real living people, no gore.

## Topic desks (set by the Trends department)
Mix three kinds of topics and set `"topic_type"` in the JSON to `science`, `world` or `conspiracy`:
- **science**: crazy premises told with real physics and biology (most videos).
- **world**: something happening around the world right now turned into a What If
  (a volcano wakes up, a record heatwave, a new space launch). No elections, wars or recent deaths.
- **conspiracy** (about 1 in 5): "What if flat Earth / the fake Moon landing / hollow Earth were TRUE?"
  Play the premise out with real science, say clearly it's a hypothetical, and end on what the
  evidence actually shows. Never endorse it. Never health, vaccines, elections, real people or
  recent tragedies: YouTube removes those and can strike the channel.

## Start from the Trends board
Before writing, read `state/trends-board.md` (refreshed every 4 hours). It lists the world
stories most likely to affect the planet (earthquakes, volcanoes, storms, solar storms, ice,
oceans) scored by the news desk, and what's trending on YouTube, TikTok and Instagram.
Base at least one of each day's scripts on it.
