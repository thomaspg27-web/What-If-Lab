# Script guide (daily script task)

Every day write:
- **3 videos for YouTube + TikTok** into `queue/` (`NNN-short-slug.json`, continue the numbering).
- **2 videos for Instagram** into `queue/instagram/` (same JSON and style, their own topics,
  leaning on luxury and crazy-but-true things, see "Luxury desk" below). Never reuse a topic
  that went to YouTube, and the other way round.
- **1 carousel for Instagram** into `queue/carousels/` ("Places you have to visit in the world",
  see "Carousel" at the end).
- **1 spotlight carousel for Instagram** into `queue/spotlights/` (see "Spotlight" at the end).
Keep each queue at 9 or fewer. Check `history.json`, `state/carousels.json`, every queue folder
(including `queue/hold/`) and `queue/done/` so no topic or place repeats.

## The brand: teach people about the world
- Look: FAST satellite world-map explainer. The camera flies place to place, countries light
  up, a caps label and a picture card pop in. No characters.
- Voice: ElevenLabs "Alan", voice only (no sound effects, no music).
- Narrator: clear and curious, not jokey. Every scene teaches one real fact (a number, place or
  cause) and pulls the viewer to the next one. Make it feel like nobody has heard this before.
  Clean: no swearing, no politics, no real living people.
- Topics: (1) a surprising fact about a country (use `data/countries/`), (2) what's happening
  to the planet right now (use `state/trends-board.md`), (3) big What If science questions.
- Length: 130-160 words, 13 scenes of ONE short sentence each, about 40-50 seconds (voice runs at 1.1x).

## Script shape (15 scenes: bait hook + wait line, see "Bait hooks", then the 13 below)
1. Hook (owner, 2026-12-15: half the viewers left after 4 s on the first reel): the single most
   shocking fact or question of the whole video, in at most 12 words, said in the first 3 seconds.
   Never a slow setup ("Almost nine tenths of..."), never a greeting. Scene 1 MUST have a `photo`
   of the most striking thing in the video: it fills the whole screen from the first frame.
   `hook_text` (2-4 words) is on screen from frame 1.
2-12. Real facts on the map, each one opening the next question. Visit real places.
13. A natural ending (owner, 2026-12-15: a forced "Twist:" sounds artificial and out of place).
    Close on the most interesting fact the story has been building to, said plainly like the
    rest of the narration, never announced ("Twist:", "here's the twist", "but wait"). It should
    feel like the story's last step, not a bolted-on surprise (one video a day is an A/B test that
    promises a big surprise at the start; this fact pays it off). Then a payoff tied to the hook, then exactly:
    "If you want to learn more about the world, hit the follow button."

See `queue/countries/` for 10 finished examples.

## Bait hooks (owner, 2026-12-15/16: keep retention high)
Give the viewer a reason to stay at every point, but only with promises the video really keeps.
No announced "twist".
- **Line 1 is a bait hook spoken straight to the viewer** (owner, 2026-12-16), e.g. "I bet you a
  million dollars you didn't know this about the world.", "I bet you didn't know some hippos live
  in the ocean.", "I bet you can't name Africa's biggest country." Max 16 words, about this video's
  topic, then line 2 teases it without giving it away. Vary the wording; don't reuse the last 3 scripts' line 1.
- **Two more hook formats** (owner, 2026-12-16), rotate all three so the feed doesn't repeat:
  - *Bold claim + payoff:* line 1 is a bold, true claim ("There's a town of 20,000 people where
    nobody walks anywhere."), and the last scene pays it off.
  - *Numbered claim + payoff + credibility:* line 1 promises a count ("3 places on Earth where
    you'd weigh less."), the video delivers exactly that many, the payoff is the last one, and one
    line names the source ("NASA satellite data shows...", "A 2024 study in Nature found...").
  Each still gets the "Wait till the end to see..." line by scene 3.
- **First 6 seconds = lines 1-3** (owner, 2026-12-16: target 90% still watching at 6 s). Line 1
  max 14 words and the hook is spoken from frame 1; lines 2-3 max 10 words each. No setup, no
  context, no "so", no names the viewer doesn't know yet. Lines 1 and 2 both get a real photo.
- **Line 3 is a retention line** (owner, 2026-12-16), e.g. "Wait till the end to see how.",
  "Wait till the end to see why nobody knows about it." The ending MUST show exactly that thing.
- So a script is 15 scenes: bait hook, a tease, wait line, then the 12-scene story below.
- **Hook, then anticipation, then the reveal at the very end** (owner, 2026-12-16). Lines 1-3 tease
  the main thing but never say it: no answer in the bait line, line 2, `hook_text` or the labels
  (bad: "I bet you didn't know Dubai has to buy sand."; good: "I bet you a million dollars you can't
  guess what Dubai has to import." + "It's the one thing it's completely surrounded by."). The middle
  builds toward it with clues and rising stakes. The last 1-2 scenes show it: what's on screen, the
  key fact, or today's news.
- **Open a loop in the hook** that only the ending closes: a question, a number with no reason
  yet, or a claim that sounds impossible ("This town has 20,000 people and no roads.").
- Never promise what the video doesn't deliver.
- **Re-hook in the middle** (one line in scenes 6-11), right where people swipe: a new question
  or a "but" that raises the stakes ("So why hasn't it happened yet?", "But the numbers get worse
  further north.").
- **Hold the best fact for last:** order the facts so they get more surprising, and close the
  hook's loop in scene 13 (said plainly, see above).
- **Never answer a question in the same line that asks it.** Ask, then answer one scene later.
- Max one loop opener every 3 scenes, each worded differently, so it doesn't sound like a formula.

## Quality gate (every script, before it goes in a queue)
Adapted from the claude-shorts-skills writing rules (MIT).
1. **Read `state/lessons.md` first** (if it exists). It is rebuilt from our own videos' 7-day
   YouTube stats: which desks, hooks and A/B variants actually got views. Follow its GOLD lines,
   avoid its ANTI line.
   Then read `state/reel-playbook.md` (if it exists): Reel Scout's rules from reels that beat their
   account's median (@pubity, @luxury and reels the owner sends). Use the hook, pacing and ending
   rules that fit our format; never copy anyone's content.
2. **Idea filter.** Drop an idea unless: the viewer already knows the place or thing; the video
   removes or reveals ONE hidden condition behind it; two questions fall out of it that the viewer
   will guess at; and at least one answer surprises most people (said plainly, never labelled a twist).
3. **No filler.** Every scene gives something new: a number, a place, a cause or a result. Cut lines
   everybody knows, repeats, size words without the number ("huge", "tons of"), hype without a fact,
   and AI tells ("delve", "game-changer", "buckle up", lists of three).
4. **No repeats.** The hook, the ending and `hook_text` must not open the same way as the last 3
   scripts (queue + done). "What if" alone doesn't count; "What if you..." three times in a row does.
5. **Lint it:** `python -m autochannel.script_lint queue/NNN-slug.json`. Fix every FAIL; fix WARNs
   unless there is a good reason.
6. **Score it** 0-10 on: hook (x2), substance (x2), curiosity chain (x1.5), natural ending (x1.5),
   picturable (x1), voice (x1), originality (x1). Queue it only at a weighted 8.0+, substance 8+
   and nothing under 6; otherwise apply the 3 best fixes and score again. (The pipeline's checker
   uses the same rubric, see `autochannel/checker.py`.)

## JSON format
{"topic": "...", "title": "under 70 chars, curiosity gap",
 "description": "2 sentences. Visuals and voice are AI-generated.",
 "hashtags": ["shorts", "whatif", ...5-8 total],
 "hook_text": "2-4 punchy words shown huge in yellow for the first seconds, e.g. ALIENS. TOMORROW.",
 "headline": "under 40 chars, 1-2 words in *stars*, e.g. What if *aliens* invaded?",
 "scenes": [13 x {"narration": "one sentence", "visual": "satellite map",
                  "map": {"focus": "real country / continent / ocean / World",
                          "highlight": ["0-4 real country names, e.g. United States of America"],
                          "color": "purple|red|orange|green|blue|yellow",
                          "fx": {"type": "wave|heat|wind|quake|storm|lava|ice|rain", "at": [lon, lat],
                                 "to": [lon, lat], "color": "red|orange|yellow|blue|cyan|white",
                                 "spin": "ccw|cw", "radius_deg": 20}},
                  "label": "1-3 CAPS words, e.g. 71% WATER",
                  "photo": "search words for a REAL photo of exactly what the sentence names, in 10+ of 13 scenes, e.g. Burj Al Arab",
                  "card": "the same as a short picture description (fallback if no real photo is found), else empty",
                  "keywords": ["1-2 exact words from narration to flash yellow"]}]}

See queue/000-aliens-invade.json for a full example.

## Rules
- Move to a new place most scenes so the camera keeps flying. Use real country names.
- Real satellite map (owner, 2026-12-15): the map is real satellite imagery and can zoom right in.
  For a city, island, volcano or landmark use focus [lon, lat, zoom] with zoom 150-500
  (e.g. Iwo Jima [141.32, 24.78, 320]); countries/oceans by name as before.
- Animate the idea ON the map with "fx" in 5-8 scenes, anchored to real coordinates: warm water
  rolling east = wave at->to, trade winds/jet stream = wind at->to, earthquake = quake at the
  epicentre, cyclone = storm (spin "ccw" north of the equator, "cw" south), eruption = lava,
  heatwave/drought/fire = heat, cold/ice = ice, floods/monsoon = rain. Only where it shows the fact.
- Photos are shown as full-screen reveals, so pick ones that fill a phone screen well.
- No "Twist:" label or forced twist line (owner: sounds artificial). End on the most surprising
  real fact, said plainly.
- Photos (owner, 2026-12-15): lots of REAL photos of the exact place or thing being talked
  about, in at least 10 of 13 scenes. The pipeline finds them on Wikimedia Commons and Pexels
  and checks each one with Grok vision. Name concrete things ("Burj Al Arab", "Lake Como
  villas"), never vague ideas ("wealth", "success"). No random or silly pictures.
- Facts must be accurate; hedge with "scientists think" when uncertain.
- No medical or financial advice, no real living people, no gore.

## Topic desks (set by the Trends department)
Mix four kinds of topics and set `"topic_type"` in the JSON to `science`, `world`, `conspiracy` or `luxury`:
- **luxury**: the world's most luxurious and craziest real places and things, told as a lesson
  with real numbers: record hotels, gold vaults, palaces, man-made islands, mega-yachts, the
  most expensive buildings. Where it is on the map, how it works, why it costs that much, and
  a surprising last fact. Informative, not bragging. No real living people, no brand logos or ads, no money
  advice. About 1 in 3 YouTube videos and most Instagram videos.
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

## Country fact database
`data/countries/<country>.json` has every country's facts, the news stories Trends filed under
it, and the videos made about it. Trends adds sourced facts every 4 hours (`verified: false`
until a script using them passes the fact check). When you write a country video, add any new
fact you used and list the script under `videos`.

## Carousel (Instagram photo post, 1 a day)
Slide 1 says "PLACES YOU HAVE TO VISIT IN THE WORLD". Slides 2-6 are one place each, with a
photo-real picture, the name, the country and one true sentence. Mix stunning nature, luxury
and crazy places, all in different countries. JSON in `queue/carousels/NNN-slug.json`:
{"topic": "short theme", "caption": "2 short lines ending with a question", "hashtags": [6-10, no #],
 "cover_photo": "picture prompt for the cover",
 "places": [5 x {"name": "Hallstatt", "country": "Austria",
                 "line": "one true, specific sentence under 16 words",
                 "photo": "picture prompt: the place, view, time of day, no people, no text"}]}

## Spotlight (Instagram photo post, 1 a day)
Cover: satellite globe + a photo + "THIS MIGHT BE THE MOST BEAUTIFUL PART OF OUR PLANET", then 19
real photos of ONE breathtaking place, taken from its Wikimedia Commons category and checked by
Grok vision. Pick places with hundreds of photos on Commons (national parks, islands, lakes,
mountain ranges, famous natural sites). JSON in `queue/spotlights/NNN-slug.json`:
{"type": "spotlight", "place": "Lofoten", "country": "Norway", "lat": 68.2, "lon": 14.0,
 "category": "exact Wikimedia Commons category, e.g. Lofoten",
 "caption": "3-5 short sentences: what and where it is, how it formed or its story, one surprising true fact, ending exactly: Have you visited here?",
 "hashtags": [8-12, no #]}
