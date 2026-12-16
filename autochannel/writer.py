"""Grok brainstorms topics; Claude picks the best and writes a tight, fact-checked script."""
import json
import os
import re

import anthropic

from . import grok

SCRIPT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["topic", "title", "description", "hashtags", "headline", "hook_text", "scenes"],
    "properties": {
        "topic": {"type": "string"},
        "topic_type": {"type": "string", "enum": ["science", "world", "conspiracy", "luxury"],
                       "description": "Which Trends desk the idea came from"},
        "title": {"type": "string", "description": "Under 70 chars, curiosity-gap title"},
        "description": {"type": "string"},
        "hashtags": {"type": "array", "items": {"type": "string"}},
        "hook_text": {"type": "string", "description": "2-4 word yellow on-screen hook for the first seconds, e.g. 'NO SLEEP. EVER.'"},
        "headline": {"type": "string", "description": "On-screen headline, under 40 chars, 1-2 key words wrapped in *stars*"},
        "scenes": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["loop", "narration", "visual", "keywords"],
                "properties": {
                    "loop": {"type": "string",
                             "enum": ["opens", "closes_opens", "keeps_open", "closes", "reveal", "tag", "follow"],
                             "description": "What this line does in the loop chain"},
                    "keywords": {"type": "array", "items": {"type": "string"},
                                 "description": "1-2 words from the narration to highlight in orange"},
                    "narration": {"type": "string"},
                    "visual": {"type": "string", "description": "Image prompt, no text in image"},
                    "map": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["focus", "highlight", "color"],
                        "properties": {
                            "focus": {"type": "string", "description": "Real country, continent, ocean, or 'World'"},
                            "highlight": {"type": "array", "items": {"type": "string"},
                                          "description": "0-4 real country names to light up"},
                            "color": {"type": "string", "enum": ["purple", "red", "orange", "green", "blue", "yellow"]},
                        },
                    },
                    "label": {"type": "string", "description": "1-3 word caps label that pops in at the top"},
                    "photo": {"type": "string", "description": "Search words for a REAL photo of exactly what this scene names (e.g. 'Burj Al Arab', 'Palm Jumeirah aerial', 'gold bars vault'); empty for none"},
                    "card": {"type": "string", "description": "Fallback picture prompt if no real photo fits; empty for none"},
                },
            },
        },
    },
}


MAP_RULES = """- FAST map style: every scene is ONE sentence (about 3 seconds). Jump place to place.
- map: focus = a real country, continent or ocean (or "World"); highlight = 0-4 real
  countries that light up; color = the fill colour. Move to a new place most scenes.
- label: 1-3 words in caps that pop in at the top (a place, a number, a punchline).
- never write "Twist:" or a forced twist; say the reveal plainly.
- photo: in every scene but the follow line, 1-4 search words for a REAL photo of exactly the place
  or thing that sentence names (a landmark, a building, an object, an animal), e.g.
  "Burj Al Arab", "Palm Jumeirah aerial", "gold bars vault". It must fit the sentence: no
  random or silly pictures, no people's faces, no logos. Empty string when nothing fits.
- card: the same thing as a short picture description, used only if no real photo is found.
"""


LOOP_CHAIN = """THE LOOP CHAIN (owner's core rule for every script, it wins over everything else):
Every hit is a chain of 3 to 4 small questions. The narrator opens a question, answers it a few
seconds later, and opens the next one in the same breath. The viewer always has a question open,
so they never scroll.
Owner's 1.2M-view reel, as open -> close pairs:
  "You start a load of laundry, then you sit down and watch it." (OPENS: why?)
  "It's better than Netflix. You pick a favorite bubble." (CLOSES, OPENS NEXT: will it win?)
  "Your bubble is winning." (for how long?)
  "40 minutes later... it pops." (CLOSES, OPENS NEXT: now what?)
  "The cycle ends. You open the door." (OPENS: what's inside?)
  "There's nothing in there." (CLOSES, OPENS NEXT: why?)
  "Your clothes are still in the basket." (OPENS)
  "You washed water." (THE REVEAL) Then the tag line.
Checklist:
1. Loop 1 opens in line 1. Something is off within 2 seconds.
2. Each loop closes in 3 to 8 s and the close opens the next one.
3. 3 to 4 loops, each bigger or weirder.
4. One time jump: "40 minutes later", "11 times", "six years later".
5. The reveal reframes the whole video.
6. Tag line right after the reveal.
7. Last line "Follow or ..." tied to the joke (e.g. "Follow, or keep thinking deserts are free sand.").
8. 70-80 words in 26-30 s. Run-on sentences, no slow fragments.
The test: write the script as open -> close pairs. If any 3-second stretch (about 8 words) has no
open question, rewrite it. Set each scene's "loop": opens | closes_opens | keeps_open | closes
(only right before the reveal) | reveal | tag | follow (the last three in that order, at the end).
Example (80 words): "Dubai sits in a desert, and it still imports sand." (opens) / "Wind rolls desert
grains too smooth for concrete, so who sells sharp sand?" (closes_opens) / "Ships haul it from
Australia, and one tower ate a mountain." (closes_opens) / "Six years later, Burj Khalifa held 330,000
cubic metres, and that was small." (closes_opens, time jump) / "The Palm island took 94 million cubic
metres." (closes) / "After water, sand is what humans use most, and it's running out." (reveal) /
"A desert, shopping for sand." (tag) / "Follow, or keep thinking deserts are free sand." (follow)
"""


def _recent_frames(n=3):
    """The hooks and endings of the last few scripts, so a new one doesn't reuse the same frame."""
    from . import script_lint
    rows = [f'- hook: "{r["scenes"][0]["narration"]}" | ending: "{script_lint._ending(r)}"'
            for r in script_lint.recent_scripts(n=n) if r.get("scenes")]
    return ("Recent videos (do not open the hook or the ending the same way):\n" + "\n".join(rows) + "\n") if rows else ""


def _lessons():
    """Lessons from our own videos' 7-day stats (written by autochannel.lessons)."""
    if not os.path.exists("state/lessons.md"):
        return ""
    return "What our own published videos taught us (follow it):\n" + open("state/lessons.md").read()[:3000] + "\n"


def _playbook():
    """Rules from reels that beat their account's median (written by autochannel.reels)."""
    from . import reels
    return reels.playbook_prompt()


def brainstorm(cfg, history):
    ch = cfg["channel"]
    recent = ", ".join(h["topic"] for h in history[-60:]) or "none yet"
    system = "You are a viral short-form video strategist who knows what is trending right now."
    user = (
        f"Niche: {ch['niche']}\nAudience: {ch['audience']}\n"
        f"Already covered (do not repeat): {recent}\n\n"
        "Give 12 fresh video ideas. For each: the topic, a first line (under 12 words) where something "
        "is off within 2 seconds, and the 3-4 questions that chain out of it, each bigger or weirder, "
        "ending on a reveal that reframes the whole thing. Favor ideas tied to current news, "
        "trends or seasons. Plain numbered list."
    )
    return grok.chat(cfg["models"]["ideas"], system, user)


def write_script(cfg, ideas, history):
    ch, v = cfg["channel"], cfg["video"]
    prompt = f"""You write narration for a faceless animated Shorts/TikTok channel.

Niche: {ch['niche']}
Audience: {ch['audience']}
Never include: {ch['avoid']}
Topics already used: {', '.join(h['topic'] for h in history[-60:]) or 'none'}

Ideas from our trend researcher:
{ideas}

Pick the idea that teaches the most surprising true thing about the world, then write the video.
Idea filter (drop an idea that fails any): (1) the viewer already knows the place or thing,
(2) something about it is off enough to open a question in line 1, (3) 3-4 questions fall out of
it, each bigger or weirder, (4) the last answer reframes the whole thing.
{_recent_frames()}{_lessons()}{_playbook()}
{LOOP_CHAIN}
Format (every video follows it, it is our brand):
{ch.get('format', '')}

Rules:
- {v['scenes']} scenes (7-10 is fine), one run-on sentence each, 70-80 words of narration in total.
- Scene 1 opens loop 1, no slow setup, no greeting, no "I bet you..." or "Wait till the end" filler
  line (those old bait lines are retired; a bait wording is fine only if line 1 is itself the
  question). Scene 1 MUST have a photo of the most striking thing in the video.
- hook_text, labels and title tease loop 1, never the reveal. Never promise what the video doesn't
  deliver, never ask and answer in the same line, no hype ("you won't believe") and no announced
  "twist". Vary the wording; don't end every line with "?" (a line that is clearly off opens a
  question too).
- Voice: a clear, curious, fast documentary narrator talking to "you". Every close is a real fact
  (a number, a place, a cause). Only the tag line and the "Follow or ..." line get a dry joke.
- No filler: every scene gives something new. Cut lines everybody already knows, repeats, size
  words without the number ("huge", "tons of"), hype with no fact behind it, and AI tells ("delve",
  "game-changer", "buckle up", lists of three).
- Hook and reveal must NOT open the same way as the recent videos above.
- Clean: no swearing, no gore, no politics, no real living people.
- Every claim must be scientifically accurate; say "scientists think" where it is uncertain.
  For fictional premises (aliens), keep the consequences grounded in real physics and biology.
- topic_type: science, world, conspiracy or luxury (from the idea's desk).
- Conspiracy topics are framed as "What if X were actually true?": play out the premise
  with real physics, make clear it is a hypothetical, and land on what the evidence really
  shows. Never claim or imply the theory is true. Never touch health, vaccines, elections,
  real living people or recent tragedies.
- Last three scenes: the reveal (said plainly), the tag line, then "Follow or ..." tied to the joke.
{MAP_RULES if v.get('visual_mode') == 'map' else ''}- visual: one map, satellite view, cross-section or diagram that explains that scene's fact,
  in this style: {v['image_style']}. Describe shapes, arrows, highlighted regions and
  zoom level. Never ask for text, labels, numbers, logos or people.
- title under 70 characters: "What If ...?", no hashtags.
- description: 2 sentences plus a note that visuals and voice are AI-generated.
- hashtags: 5 to 8, without the # sign, include shorts.
- headline: the on-screen title shown the whole video, under 40 characters, with the 1-2 most
  striking words wrapped in *stars* (e.g. "What if the *Moon* vanished?").
- hook_text: 2-4 punchy words shown huge in yellow during the first seconds (e.g. "2 CAR ENGINES?").
- keywords: for each scene, 1-2 exact words from its narration (numbers, big nouns) to flash orange.
"""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return _grok_json(cfg, prompt)
    client = anthropic.Anthropic()
    resp = client.beta.messages.create(
        model=cfg["models"]["script"],
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={
            "effort": "high",
            "format": {"type": "json_schema", "schema": SCRIPT_SCHEMA},
        },
        messages=[{"role": "user", "content": prompt}],
    )
    if resp.stop_reason == "refusal":
        raise RuntimeError("Claude declined this topic; will retry with new ideas next run")
    text = "".join(b.text for b in resp.content if b.type == "text")
    script = json.loads(text)
    if len(script["scenes"]) < 3:
        raise ValueError("Script came back with too few scenes")
    return script


def _grok_json(cfg, prompt):
    """Fallback writer when there is no Claude API key: Grok returns the same JSON."""
    text = grok.chat(cfg["models"].get("scout", "grok-4.7"),
                     "Return only valid JSON matching this schema, no prose:\n" + json.dumps(SCRIPT_SCHEMA),
                     prompt, temperature=0.8)
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0) if m else text)


def _grok_json_verdict(cfg, prompt, schema):
    text = grok.chat(cfg["models"].get("scout", "grok-4.7"),
                     "Return only valid JSON matching this schema, no prose:\n" + json.dumps(schema),
                     prompt, temperature=0.3)
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0) if m else text)
