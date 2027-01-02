# Script guide (daily script task)

**Owner, 2026-12-18: the channel is now Gerald the goose.** Every day write **3 funny Gerald
skits** into `queue/gerald/` (`NNN-gerald-short-slug.json`, continue the numbering, check
`queue/gerald/done/` too) and send all 3 to the owner in the thread, full dialogue, so he can read
them. Write 3 every day, whatever is already in the queue (no queue cap for Gerald skits; ignore any
"keep the queue at 9" or "7 scenes" wording in the task prompt, this guide wins).

**Owner, 2026-12-22: "keep posting the skits even without my approval", to TikTok, Instagram and
YouTube.** Don't wait for a pick and don't render or post yourself: the "Post a Gerald skit"
workflow (`gerald/`, 3 a day) renders the next skit in `queue/gerald/` and posts it (Instagram +
TikTok uncut, YouTube bleeped). A skit that only works on a date (a holiday, a news hook) goes in
`state/gerald.json` "priority" so it posts first; tell the owner what you queued.

**Write for the automatic renderer** (`gerald/render.py`): it reads `set` ("store", "town", "court",
or any house/room/office = living room), puts the cast on stage and cuts to whoever speaks. It draws
the cast, the golf cart (when the text says "golf cart" in a town skit, with rockets if it mentions
fireworks), the Moon and night sky ("night"/"moon" in the first shot), and a Christmas living room.
Any other prop in a `shot` note is not drawn, so the joke must work from the dialogue alone. Use
the `amongus` sfx on the line (or the beat before it) where a character is revealed: they stay off
screen until then. Swears are bleeped for YouTube automatically.

Do not write map/What If videos, Instagram map videos, carousels or spotlights any more: those
formats are retired until the owner turns them back on. (The old "What If" scripts were rewritten
as Gerald skits 001-013 on 2026-12-18; old map scripts sit in `queue/hold/`, never use them.)

Check every file in `queue/gerald/` (and `queue/gerald/done/`) so no premise, opener or ending repeats.
See `queue/gerald/` for finished examples.

## The format: unhinged cartoon storytime skit
- Low-poly cartoon, all dialogue between characters. **No narrator. Ever.**
- 25-30 seconds: **50-85 spoken words, 10-14 lines** plus 0-3 silent `beat`s. Short lines,
  quick back-and-forth. Hard cut on every line.
- Profanity is fine and expected (the YouTube cut gets bleeped automatically, IG/TikTok run uncut).
  Funny and unhinged, never mean to real groups. Cartoon slapstick only: no blood, no gore,
  no real people, no slurs, nothing sexual beyond the Brenda innuendo.

## The cast (keep them consistent)
- **Gerald** (`gerald`): the goose. Deadpan, smug, zero shame, always one step ahead. Talks like a
  guy who has never once been wrong. Running line: "I'm a fucking goose." (use it in at most 1 of
  each day's 3 skits, it gets old).
- **Brenda** (`brenda`): cashier at the store, the cop's wife, very obviously sleeping with Gerald.
  Calls the cop "babe". Flat, unbothered, always on Gerald's side.
- **The cop** (`cop`): Brenda's husband. Loud, furious, always the last to know. Owns the golf cart.
- **The judge** (`judge`): only in court skits. Tired of Gerald.
- A one-off character is fine once in a while; add `"extra_voices": {"name": "voice description"}`.

Running gags to reuse (not all at once): the cop's golf cart (Gerald keeps stealing it, once with a
jet engine), Gerald getting carded at the store, Gerald and Brenda, "Brenda?!" from the cop, Gerald
already owning something of the cop's.

## Topics
Everyday situations blown up (the store, a traffic stop, court, a date, a holiday), plus a news or
science hook from the last few days, found with a quick web search, dropped into Gerald's world
("record heatwave" = Gerald buys all the ice). Use a real fact or number as a setup line when it fits, never as a lecture.
At least one of each day's 3 skits should use a current news or science story. Check it against a real
source. Don't use `state/trends-board.md`: that scan was turned off on 2026-12-23 and the file is out of date.

## How a skit works (owner's notes)
1. **Line 1 is already a problem.** Someone is mad, confused or caught. No setup lines, no "so".
2. **Gerald answers every question in the worst possible way**, short and calm. Each answer opens
   the next question (the loop chain: there is always a question open, never 3 seconds without one).
3. **Escalate 3-4 times**, each step bigger or weirder.
4. **One reveal** that flips the scene (it's Brenda, it's the cop's stuff, Gerald planned it).
   A silent `beat` with a riser before it works well.
5. **Strong ending (owner: endings must hit).** The last line is the hardest punchline of the skit,
   ideally a callback that recontextualises something said earlier. Never end on a reaction,
   an explanation, a "Follow" line or a soft line. Cut right after it.
6. Read it out loud: if a line could be cut without losing a laugh, cut it.

## Sound effects (owner, 2026-12-16)
Put at most one `sfx` on a line: `fahh` = grab attention (line 1), `riser` = build suspense,
`whoosh` = transition, `amongus` = unexpected reveal, `core` = make a statement land (the last
line), `vineboom` = comedic statement, `bang` = a crash. 4-7 per skit.

## Titles and text
- `title`: under 50 chars, "Goose ..." plus 1-2 emoji, teases line 1, never the ending.
- `title_youtube`: same but clean (no swears).
- `description`: one or two lines about the skit, then a blank line and
  "Follow or Gerald ... next." tied to the joke.
- `hashtags`: max 5, no #, always `goose`, `funny`, `animation`, `comedy` + one topic tag.

## JSON format
{"format": "gerald", "topic": "one-line premise", "set": "store|town|court|... (where it happens)",
 "title": "...", "title_youtube": "...", "description": "...", "hashtags": ["goose", "funny", "animation", "comedy", "x"],
 "cast": ["brenda", "cop", "gerald"],
 "lines": [
   {"who": "gerald|brenda|cop|judge|<extra>", "line": "exact spoken words",
    "shot": "what we see: framing + action", "sfx": "optional, see above",
    "keywords": ["1-2 exact words from the line to flash red"]},
   {"who": "beat", "seconds": 0.6-1.2, "shot": "silent visual gag", "sfx": "optional"}
 ]}

## Quality gate (every skit, before it goes in the queue)
Score 0-10: opening line (x2), laughs per line (x2), escalation (x1.5), ending (x2), character
voice (x1), originality vs the rest of `queue/gerald/` (x1). Queue it only at a weighted 8.0+ with
the ending 8+; otherwise rewrite the weakest lines and score again.

# Retired formats (kept for reference, do not write)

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
