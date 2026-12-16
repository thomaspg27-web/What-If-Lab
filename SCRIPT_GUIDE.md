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
- Narrator: clear and curious, fast, talking to "you". Every scene closes one question with a real
  fact (a number, place or cause) and opens the next one (the loop chain below). Only the tag line
  and the "Follow or ..." line get a dry joke. Make it feel like nobody has heard this before.
  Clean: no swearing, no politics, no real living people.
- Topics: (1) a surprising fact about a country (use `data/countries/`), (2) what's happening
  to the planet right now (use `state/trends-board.md`), (3) big What If science questions.
- Length: **70-80 words in 26-30 seconds**, 7-10 scenes of one run-on sentence each (owner,
  2026-12-16, "the loop chain"; replaces the old 130-160 words / 15 scenes).

## THE LOOP CHAIN (owner, 2026-12-16): the core rule of every script
Every hit is a chain of 3 to 4 small questions. The narrator opens a question, answers it a few
seconds later, and opens the next one in the same breath. The viewer always has a question open,
so they never scroll. This rule wins over anything else in this guide.

Owner's breakdown of his 1.2M-view washing machine reel:

| Line | Loop |
|---|---|
| "You start a load of laundry, then you sit down and watch it." *Why?* | OPENS |
| "It's better than Netflix. You pick a favorite bubble." *Will it win?* | CLOSES, OPENS NEXT |
| "Your bubble is winning." *For how long?* | |
| "40 minutes later... it pops." *Now what?* | CLOSES, OPENS NEXT |
| "The cycle ends. You open the door." *What's inside?* | OPENS |
| "There's nothing in there." *Why?* | CLOSES, OPENS NEXT |
| "Your clothes are still in the basket." | OPENS |
| "You washed water." | THE REVEAL |
| Then the tag line. | |

### The script checklist
1. **Loop 1 opens in line 1.** Something is off within 2 seconds.
2. **Each loop closes in 3 to 8 s** and the close opens the next one.
3. **3 to 4 loops**, each bigger or weirder.
4. **One time jump**: "40 minutes later", "11 times", "six years later".
5. **The reveal reframes the whole video.**
6. **Tag line right after the reveal** (short and punchy, a wry one-liner about the reveal).
7. **"Follow or ..." tied to the joke** is the last line, e.g. "Follow, or keep thinking deserts are
   free sand." It replaces the old fixed "If you want to learn more about the world..." sign-off.
8. **70-80 words in 26-30 s.** Run-on sentences, no slow fragments.

**The test:** write the script as open -> close pairs. If any 3-second stretch has no open question,
rewrite it. Mark every scene with its `"loop"` beat (see JSON format) so the linter can check it.

### How the old rules fit the chain
- The **bait line** ("I bet you...") and the **"Wait till the end to see..." line** are retired as
  required lines. Line 1 must itself open loop 1. A bait wording is fine only if line 1 is the
  question ("I bet you can't guess what Dubai imports."). Never spend a line on "wait till the end":
  it is a promise, not a question, and it eats 3 of the 30 seconds.
- The re-hook in the middle is now automatic: every close opens the next loop.
- Still true: hook, anticipation, then the reveal at the very end; never promise what the video
  doesn't deliver; never ask and answer in the same line (the close comes in the next line); no
  announced "twist" (say the reveal plainly); real facts, numbers and places in every line.
- A question can be spoken ("so who sells the sharp kind?") or implied by a line that is clearly
  off ("Dubai sits in a desert, and it still imports sand."). Vary the wording; don't make every line
  end in "?".
- `hook_text`, labels and the title tease loop 1, never the reveal.

### Example (see `samples/loop-chain-example.json`, 80 words)
| Scene | Narration | loop |
|---|---|---|
| 1 | Dubai sits in a desert, and it still imports sand. *(why?)* | opens |
| 2 | Wind rolls desert grains too smooth for concrete, so who sells sharp sand? | closes_opens |
| 3 | Ships haul it from Australia, and one tower ate a mountain. *(how much?)* | closes_opens |
| 4 | Six years later, Burj Khalifa held 330,000 cubic metres, and that was small. *(time jump; what's big?)* | closes_opens |
| 5 | The Palm island took 94 million cubic metres. | closes |
| 6 | After water, sand is what humans use most, and it's running out. | reveal |
| 7 | A desert, shopping for sand. | tag |
| 8 | Follow, or keep thinking deserts are free sand. | follow |

## Script shape
1. Loop 1 opens (scene 1). Scene 1 MUST have a `photo` of the most striking thing in the video: it
   fills the whole screen from the first frame. `hook_text` (2-4 words) is on screen from frame 1.
2. Loops 2-4: each scene closes the open question with a real fact (a number, place or cause) shown
   on the map, and opens the next one in the same sentence. One of them has the time jump.
3. The reveal: the fact that reframes the whole video, said plainly.
4. The tag line, right after.
5. "Follow or ..." tied to the joke.

See `samples/loop-chain-example.json` for a finished example. (`queue/countries/` and older queued
scripts use the old 15-scene format.)

## Quality gate (every script, before it goes in a queue)
Adapted from the claude-shorts-skills writing rules (MIT).
1. **Read `state/lessons.md` first** (if it exists). It is rebuilt from our own videos' 7-day
   YouTube stats: which desks, hooks and A/B variants actually got views. Follow its GOLD lines,
   avoid its ANTI line.
   Then read `state/reel-playbook.md` (if it exists): Reel Scout's rules from reels that beat their
   account's median (@pubity, @luxury and reels the owner sends). Use the hook, pacing and ending
   rules that fit our format; never copy anyone's content.
2. **Idea filter.** Drop an idea unless: the viewer already knows the place or thing; something about
   it is off enough to open a question in line 1; 3-4 questions fall out of it, each bigger or
   weirder; and the last answer reframes the whole thing (said plainly, never labelled a twist).
3. **No filler.** Every scene gives something new: a number, a place, a cause or a result. Cut lines
   everybody knows, repeats, size words without the number ("huge", "tons of"), hype without a fact,
   and AI tells ("delve", "game-changer", "buckle up", lists of three).
4. **No repeats.** The hook, the ending and `hook_text` must not open the same way as the last 3
   scripts (queue + done). "What if" alone doesn't count; "What if you..." three times in a row does.
5. **Lint it:** `python -m autochannel.script_lint queue/NNN-slug.json`. It checks the loop chain
   (beats, 3-4 loops, closes in 3-8 s, no 3-second gap, reveal -> tag -> "Follow or ...", 70-80 words).
   Fix every FAIL; fix WARNs unless there is a good reason.
6. **Score it** 0-10 on: hook (x2), substance (x2), loop chain (x1.5), reveal + tag + follow (x1.5),
   picturable (x1), voice (x1), originality (x1). Queue it only at a weighted 8.0+, substance 8+
   and nothing under 6; otherwise apply the 3 best fixes and score again. (The pipeline's checker
   uses the same rubric, see `autochannel/checker.py`.)

## JSON format
{"topic": "...", "title": "under 70 chars, curiosity gap",
 "description": "2 sentences. Visuals and voice are AI-generated.",
 "hashtags": ["shorts", "whatif", ...5-8 total],
 "hook_text": "2-4 punchy words shown huge in yellow for the first seconds, e.g. ALIENS. TOMORROW.",
 "headline": "under 40 chars, 1-2 words in *stars*, e.g. What if *aliens* invaded?",
 "scenes": [7-10 x {"loop": "opens|closes_opens|keeps_open|closes|reveal|tag|follow",
                  "narration": "one run-on sentence", "visual": "satellite map",
                  "map": {"focus": "real country / continent / ocean / World",
                          "highlight": ["0-4 real country names, e.g. United States of America"],
                          "color": "purple|red|orange|green|blue|yellow",
                          "fx": {"type": "wave|heat|wind|quake|storm|lava|ice|rain", "at": [lon, lat],
                                 "to": [lon, lat], "color": "red|orange|yellow|blue|cyan|white",
                                 "spin": "ccw|cw", "radius_deg": 20}},
                  "label": "1-3 CAPS words, e.g. 71% WATER",
                  "photo": "search words for a REAL photo of exactly what the sentence names, in every scene but the follow line, e.g. Burj Al Arab",
                  "card": "the same as a short picture description (fallback if no real photo is found), else empty",
                  "keywords": ["1-2 exact words from narration to flash yellow"]}]}

`loop` beats: `opens` = opens a question; `closes_opens` = answers the open one and opens the next;
`keeps_open` = the same question is still open (e.g. "Your bubble is winning. For how long?");
`closes` = answers it with nothing new open (only right before the reveal, or the next scene must
open within 3 s); `reveal`, `tag`, `follow` = the last three lines, in that order.
See samples/loop-chain-example.json for a full example.

## Rules
- Move to a new place most scenes so the camera keeps flying. Use real country names.
- Real satellite map (owner, 2026-12-15): the map is real satellite imagery and can zoom right in.
  For a city, island, volcano or landmark use focus [lon, lat, zoom] with zoom 150-500
  (e.g. Iwo Jima [141.32, 24.78, 320]); countries/oceans by name as before.
- Animate the idea ON the map with "fx" in 3-5 scenes, anchored to real coordinates: warm water
  rolling east = wave at->to, trade winds/jet stream = wind at->to, earthquake = quake at the
  epicentre, cyclone = storm (spin "ccw" north of the equator, "cw" south), eruption = lava,
  heatwave/drought/fire = heat, cold/ice = ice, floods/monsoon = rain. Only where it shows the fact.
- Photos are shown as full-screen reveals, so pick ones that fill a phone screen well.
- No "Twist:" label or forced twist line (owner: sounds artificial). The reveal is said plainly.
- Photos (owner, 2026-12-15): lots of REAL photos of the exact place or thing being talked
  about, in every scene but the follow line. The pipeline finds them on Wikimedia Commons and Pexels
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
