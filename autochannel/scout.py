"""Trend Scout bot: Grok searches X and the web for what is blowing up in the niche right now.

Runs once per day (cached in state/trends-YYYY-MM-DD.md) and feeds every script that day.
"""
import datetime as dt
import os

import requests

from . import grok


def _responses_text(js):
    if js.get("output_text"):
        return js["output_text"]
    out = []
    for item in js.get("output", []):
        if item.get("type") == "message":
            for c in item.get("content", []):
                if c.get("type") in ("output_text", "text"):
                    out.append(c.get("text", ""))
    return "\n".join(out)


CONSPIRACY_DESK = (
    "C) Conspiracy theories people are talking about this week (flat Earth, fake Moon landing, "
    "hollow Earth, Area 51, the Moon being hollow, simulation theory). Turn each into a "
    "'What if it were TRUE?' science test: the video plays the premise out with real physics "
    "and shows why the evidence says otherwise. Skip anything about health, vaccines, "
    "elections, real living people, or recent tragedies: those are banned on YouTube.\n"
)


def scout(cfg, history, extra_topics=(), desks=""):
    today = dt.date.today()
    os.makedirs("state", exist_ok=True)
    cache = f"state/trends-{today.isoformat()}.md"
    if os.path.exists(cache):
        return open(cache).read()

    ch = cfg["channel"]
    t = cfg.get("trends", {})
    recent = ", ".join(h["topic"] for h in history[-90:]) or "none yet"
    asks = ("\nThe owner specifically requested these topics, include them first: "
            + "; ".join(extra_topics)) if extra_topics else ""
    prompt = (
        f"You are the Trend Scout for a faceless Shorts/TikTok/Reels channel.\nNiche: {ch['niche']}\n"
        f"Audience: {ch['audience']}\nAlready covered, do not repeat: {recent}{asks}\n\n"
        "Search X and the web for the last 7 days. Cover three desks:\n"
        "A) Science and space: news, viral posts, questions people keep asking, and short-form "
        "videos in this niche getting far more views than usual.\n"
        "B) World: big events happening around the world (disasters, discoveries, weather, space "
        "launches, strange news) that make a good 'What if' premise. No elections, wars, or "
        "tragedies where people died recently.\n"
        f"{CONSPIRACY_DESK if t.get('conspiracies', True) else ''}"
        + (f"\nOur own desks already scanned today (use them, they are fresh):\n{desks}\n\n" if desks else "")
        + "Then give 15 video ideas ranked by viral potential, mixing the desks. For each: the "
        "desk letter, the 'What if...' topic, a scroll-stopping first line under 12 words, and one "
        "sentence on why it should perform now (cite the trend). Plain numbered list."
    )
    body = {
        "model": cfg["models"].get("scout", "grok-4.7"),
        "input": prompt,
        "tools": [
            {"type": "x_search", "from_date": (today - dt.timedelta(days=7)).isoformat(),
             "to_date": (today + dt.timedelta(days=1)).isoformat()},
            {"type": "web_search"},
        ],
    }
    try:
        r = requests.post(f"{grok.API}/responses", headers=grok._headers(), json=body, timeout=600)
        r.raise_for_status()
        text = _responses_text(r.json())
        if not text.strip():
            raise RuntimeError("empty scout report")
    except Exception as e:  # fall back to plain Grok brainstorming
        print(f"    live trend search failed ({e}); using Grok brainstorm")
        text = grok.chat(cfg["models"]["ideas"], "You are a viral short-form video strategist.", prompt)
    with open(cache, "w") as f:
        f.write(text)
    return text
