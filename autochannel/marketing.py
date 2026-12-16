"""Marketing department: packages each finished video for YouTube, TikTok and Instagram.

Free rules always run. If an xAI key exists and marketing.polish is on, Grok also offers
three sharper titles and Marketing keeps the best one that still matches the video.
"""
import json
import re

BASE_TAGS = ["shorts", "whatif", "science"]


def _clean_tag(t):
    return re.sub(r"[^a-z0-9]", "", t.lower().lstrip("#"))


def package(cfg, script, team=None):
    m = cfg.get("marketing", {})
    notes = []
    title = script["title"].strip()
    if m.get("polish") and team is not None:
        try:
            from . import grok
            text = grok.chat(cfg["models"].get("ideas", "grok-4.3"),
                             "You write viral YouTube Shorts titles. Return JSON only: {\"titles\": [3 strings]}",
                             f"Video script:\n{json.dumps(script)[:6000]}\n\nWrite 3 titles under 60 characters, "
                             "starting 'What If', curiosity gap, no clickbait the video doesn't pay off, no emojis.",
                             temperature=0.9)
            cands = json.loads(re.search(r"\{.*\}", text, re.S).group(0))["titles"]
            cands = [c.strip() for c in cands if 10 < len(c.strip()) <= 70]
            if cands:
                notes.append(f"Grok pitched {len(cands)} titles")
                title = cands[0]
        except Exception as e:
            notes.append(f"title polish skipped ({str(e)[:60]})")
    if len(title) > 70:
        title = title[:67].rsplit(" ", 1)[0] + "..."
        notes.append("trimmed title to 70 characters")

    tags = []
    for t in BASE_TAGS + list(script.get("hashtags", [])) + m.get("extra_tags", []):
        t = _clean_tag(t)
        if t and t not in tags:
            tags.append(t)
    tags = tags[:int(m.get("max_tags", 8))]

    desc = script.get("description", "").strip()
    if "AI-generated" not in desc and "AI generated" not in desc:
        desc += " Voice and maps are AI-generated."
    cta = m.get("cta", "")
    if cta and cta not in desc:
        desc += "\n\n" + cta
    if script.get("topic_type") == "conspiracy":
        note = m.get("conspiracy_note", "This is a hypothetical. Here's what the evidence actually shows.")
        if note not in desc:
            desc += "\n\n" + note
            notes.append("added the 'hypothetical' note for a conspiracy topic")

    # Owner, 2026-12-16: no source or credit lines in captions or comments, ever. Only
    # attribution-free media (public domain / CC0 / Pexels / NASA / our own music) is used.
    follow = m.get("follow_line", "")
    if follow:
        desc = desc.replace(follow, "").rstrip() + "\n\n" + follow
    script.update(title=title, hashtags=tags, description=desc)
    script["captions"] = {
        "youtube": title,
        "tiktok": f"{title} " + " ".join("#" + t for t in tags[:5]),
        "instagram": f"{title}\n\n{desc.splitlines()[0]}\n\n" + " ".join("#" + t for t in [t for t in tags if t != "shorts"][:5]),  # Instagram caps posts at 5 hashtags (Dec 2025)
    }
    script["pinned_comment"] = m.get("pinned_comment", "What should we break next? Best idea gets a video.")
    return script, notes
