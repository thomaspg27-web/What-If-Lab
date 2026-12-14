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
                },
            },
        },
    },
}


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

Pick the single idea most likely to hold viewers to the end. Prefer an everyday,
personal "What if you...?" that every viewer has wondered about, then write the video.

Format (every video follows it, it is our brand):
{ch.get('format', '')}

Rules:
- Exactly {v['scenes']} scenes, about {words} words of narration in total.
- Scene 1 narration is the hook: the question to the viewer plus "Dummy volunteered." No greeting.
- Each scene is one rung of the ladder: a time stamp or step, one true fact, and what visibly
  happens to Dummy, a bit more absurd each time. Short sentences, deadpan spoken rhythm.
- Funny but clean: no swearing, no gore; Dummy gets comically wrecked, never hurt in a gross way.
- Every claim must be scientifically accurate; say "scientists think" where it is uncertain.
- Last scene: callback to the opening, then exactly "Experiment over. Dummy's fine. Probably."
- visual: what Dummy is doing in that scene and where, in this style: {v['image_style']}.
  Call him "Dummy" (his look is added automatically, do not describe it). Simple sets, one clear
  action per scene. Never ask for text, logos or real people.
- title under 70 characters: "What happens if you ...?" or "What if you ...?", no hashtags.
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
