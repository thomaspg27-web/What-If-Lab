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
                "required": ["narration", "visual", "keywords"],
                "properties": {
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
- never write "Twist:" or a forced twist; end on the most surprising real fact, said plainly.
- photo: in at least 10 of the scenes, 1-4 search words for a REAL photo of exactly the place
  or thing that sentence names (a landmark, a building, an object, an animal), e.g.
  "Burj Al Arab", "Palm Jumeirah aerial", "gold bars vault". It must fit the sentence: no
  random or silly pictures, no people's faces, no logos. Empty string when nothing fits.
- card: the same thing as a short picture description, used only if no real photo is found.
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
        "Give 12 fresh video ideas. For each: the topic and a scroll-stopping first line "
        "(under 12 words) that creates an open loop. Favor ideas tied to current news, "
        "trends or seasons. Plain numbered list."
    )
    return grok.chat(cfg["models"]["ideas"], system, user)


def write_script(cfg, ideas, history):
    ch, v = cfg["channel"], cfg["video"]
    words = int(v["target_seconds"] * 2.6)
    prompt = f"""You write narration for a faceless animated Shorts/TikTok channel.

Niche: {ch['niche']}
Audience: {ch['audience']}
Never include: {ch['avoid']}
Topics already used: {', '.join(h['topic'] for h in history[-60:]) or 'none'}

Ideas from our trend researcher:
{ideas}

Pick the idea that teaches the most surprising true thing about the world, then write the video.
Idea filter (drop an idea that fails any): (1) the viewer already knows the place or thing,
(2) the video removes or reveals ONE hidden condition behind it ("what if the Moon's pull
stopped", "why this town has no roads"), (3) two questions fall out of it that the viewer will
guess at, (4) at least one answer surprises most people.
{_recent_frames()}{_lessons()}{_playbook()}

Format (every video follows it, it is our brand):
{ch.get('format', '')}

Rules:
- Exactly {v['scenes']} scenes, about {words} words of narration in total.
- Scenes 1-2 are the hook (bait line, then a tease that hints at the payoff without giving it away,
  at most 12 words), no slow setup, no greeting (viewers decide in 3 seconds). Scene 1 MUST have
  a photo of the most striking thing in the video: it fills the screen from the first frame.
- Bait hooks for retention (owner rule, 2026-12-16), honest:
  scene 1 uses one of three hook formats, rotated (never the same as the last video): a bait line
  spoken to the viewer, a bold true claim with its payoff at the end ("There's a town of 20,000
  people where nobody walks anywhere."), or a numbered claim ("3 places on Earth where you'd weigh
  less.") that delivers exactly that many with the best one last and one credibility line naming
  the source ("NASA satellite data shows..."). For the bait line: max 16 words, e.g. "I bet you a million dollars you
  didn't know this about the world." or "I bet you didn't know some hippos live in the ocean."
  (vary it, never the same as the recent videos); scene 2 teases it without giving it away; scene 3 is a
  retention line like "Wait till the end to see how." and the last scene MUST show exactly that;
  hook, then anticipation, then the reveal at the very end: scenes 1-3, hook_text and labels
  tease the main thing but never say it, the middle builds toward it with clues, and only the
  last 1-2 scenes show it (the key fact, what's on screen, or today's news);
  open a loop in the hook that only the last scene closes; one re-hook line in scenes 6-11
  (a new question or a "but" that raises the stakes); facts get more surprising toward the end;
  never ask and answer in the same line; never promise what the video doesn't deliver; no hype
  ("you won't believe") and no announced "twist". Vary the wording.
- Voice: a clear, curious documentary narrator. Not jokey. Every scene teaches one real fact
  (a number, a place, a cause) and makes the viewer want the next one: open questions,
  "but here's what almost nobody knows", reveals. Make it feel like information nobody has heard.
- No filler: every scene gives something new (a number, a place, a cause or a result). Cut lines
  everybody already knows, lines that repeat an earlier one, size words without the number
  ("huge", "tons of", "super strong"), hype with no fact behind it, and AI tells ("delve",
  "game-changer", "buckle up", lists of three).
- Natural ending: close on the most interesting fact the story has been building to, said plainly
  like every other line. Never announce it ("Twist:", "here's the twist", "but wait") and never
  bolt on a surprise that doesn't follow from the story. The payoff loops back to the hook.
  Hook and ending must NOT open the same way as the recent videos above.
- Clean: no swearing, no gore, no politics, no real living people.
- Every claim must be scientifically accurate; say "scientists think" where it is uncertain.
  For fictional premises (aliens), keep the consequences grounded in real physics and biology.
- topic_type: science, world, conspiracy or luxury (from the idea's desk).
- Conspiracy topics are framed as "What if X were actually true?": play out the premise
  with real physics, make clear it is a hypothetical, and land on what the evidence really
  shows. Never claim or imply the theory is true. Never touch health, vaccines, elections,
  real living people or recent tragedies.
- Last scene: the natural ending above, a payoff that ties back to the hook, then exactly: "If you want to learn more about the world, hit the follow button."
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
