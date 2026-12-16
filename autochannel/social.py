"""Trends social desk: what is trending on YouTube, TikTok and Instagram right now.

  - YouTube: the official Data API (free key, YOUTUBE_API_KEY secret): most popular
    videos in several countries plus the most-viewed "What if" Shorts of the week.
  - TikTok and Instagram have no public trending API, so Grok searches the web and X
    for what is blowing up on each (sounds, formats, hashtags, topics).
Cached once a day in state/social-YYYY-MM-DD.json.
"""
import datetime as dt
import json
import os
import re

import requests

YT = "https://www.googleapis.com/youtube/v3"


def youtube(cfg):
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        return [], "no YOUTUBE_API_KEY (free from Google Cloud), skipped"
    out = []
    for region in cfg.get("regions", ["US", "GB", "CA", "AU", "IN"]):
        r = requests.get(f"{YT}/videos", params={"part": "snippet,statistics", "chart": "mostPopular",
                         "regionCode": region, "maxResults": 15, "key": key}, timeout=30)
        r.raise_for_status()
        for v in r.json().get("items", []):
            out.append({"platform": "YouTube", "where": f"Trending {region}", "title": v["snippet"]["title"],
                        "channel": v["snippet"]["channelTitle"], "views": int(v["statistics"].get("viewCount", 0)),
                        "link": f"https://youtu.be/{v['id']}"})
    since = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    for q in cfg.get("youtube_searches", ["what if", "what would happen if", "earth news"]):
        r = requests.get(f"{YT}/search", params={"part": "snippet", "q": q, "type": "video", "videoDuration": "short",
                         "order": "viewCount", "publishedAfter": since, "maxResults": 15, "key": key}, timeout=30)
        r.raise_for_status()
        ids = [i["id"]["videoId"] for i in r.json().get("items", [])]
        if not ids:
            continue
        r = requests.get(f"{YT}/videos", params={"part": "snippet,statistics", "id": ",".join(ids), "key": key}, timeout=30)
        r.raise_for_status()
        for v in r.json().get("items", []):
            out.append({"platform": "YouTube Shorts", "where": f"top '{q}' this week", "title": v["snippet"]["title"],
                        "channel": v["snippet"]["channelTitle"], "views": int(v["statistics"].get("viewCount", 0)),
                        "link": f"https://youtube.com/shorts/{v['id']}"})
    seen, uniq = set(), []
    for v in sorted(out, key=lambda v: -v["views"]):
        if v["link"] not in seen:
            seen.add(v["link"])
            uniq.append(v)
    return uniq[:40], f"{len(uniq)} videos"


def tiktok_instagram(cfg, niche):
    from . import grok
    from .scout import _responses_text
    today = dt.date.today()
    prompt = (
        "Search TikTok, Instagram Reels and YouTube Shorts coverage on the web and on X from the last 7 days. "
        f"Our channel: {niche}\n"
        "For EACH platform (TikTok, Instagram), list the 8 things trending right now that a science / world-news "
        "'What if' channel could ride: viral topics, formats, hashtags and sounds, especially anything about "
        "Earth, space, disasters, weird science, conspiracy theories or world events. "
        'Return JSON only: {"items": [{"platform": "TikTok|Instagram", "type": "topic|format|hashtag|sound", '
        '"name": "...", "why": "one sentence with evidence (views, creator, date)", "whatif": "a What If video idea riding it"}]}'
    )
    body = {"model": cfg.get("model", "grok-4.7"), "input": prompt,
            "tools": [{"type": "web_search"},
                      {"type": "x_search", "from_date": (today - dt.timedelta(days=7)).isoformat(),
                       "to_date": (today + dt.timedelta(days=1)).isoformat()}]}
    r = requests.post(f"{grok.API}/responses", headers=grok._headers(), json=body, timeout=600)
    r.raise_for_status()
    text = _responses_text(r.json())
    m = re.search(r"\{.*\}", text, re.S)
    items = json.loads(m.group(0) if m else text).get("items", [])
    return items, f"{len(items)} trends"


def today(cfg, log=print, force=False):
    os.makedirs("state", exist_ok=True)
    path = f"state/social-{dt.date.today().isoformat()}.json"
    if os.path.exists(path) and not force:
        return json.load(open(path))
    sc = cfg.get("social", {})
    d = {"youtube": [], "tiktok_instagram": [], "notes": {}}
    try:
        d["youtube"], d["notes"]["YouTube"] = youtube(sc)
    except Exception as e:
        d["notes"]["YouTube"] = f"failed: {str(e)[:80]}"
    if os.environ.get("XAI_API_KEY"):
        try:
            d["tiktok_instagram"], d["notes"]["TikTok + Instagram"] = tiktok_instagram(
                {**sc, "model": cfg["models"].get("scout", "grok-4.7")}, cfg["channel"]["niche"])
        except Exception as e:
            d["notes"]["TikTok + Instagram"] = f"failed: {str(e)[:80]}"
    else:
        d["notes"]["TikTok + Instagram"] = "no XAI_API_KEY, skipped"
    log("Social desk: " + "; ".join(f"{k} {v}" for k, v in d["notes"].items()))
    json.dump(d, open(path, "w"), indent=1)
    for old in sorted(f for f in os.listdir("state") if f.startswith("social-"))[:-7]:
        os.remove(os.path.join("state", old))
    return d


def board_text(d):
    lines = [f"- [{v['platform']}, {v['where']}] {v['title']} ({v['views']:,} views)" for v in d.get("youtube", [])[:15]]
    lines += [f"- [{t.get('platform')}, {t.get('type')}] {t.get('name')}: {t.get('why')} Idea: {t.get('whatif')}"
              for t in d.get("tiktok_instagram", [])[:16]]
    return "\n".join(lines)
