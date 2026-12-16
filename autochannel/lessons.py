"""7-day lessons: learn from our own published videos (idea from fahniazz/claude-shorts-skills, MIT).

Seven days after a video goes out, fetch its YouTube views, likes and comments (free YouTube Data
API key, YOUTUBE_API_KEY secret) and rebuild state/lessons.md:
  - every measured video, best first, with its hook and how it did against the median,
  - averages per topic desk and per A/B hook variant,
  - up to 3 GOLD lessons (what the best videos share) and 1 ANTI lesson (what the worst share),
    written by Grok when XAI_API_KEY is set.
The writer, the checker and the daily script task read state/lessons.md before writing.

    python -m autochannel.lessons          # runs from the Trends workflow every 4 hours
"""
import datetime as dt
import glob
import json
import os
import statistics

import requests
import yaml

STATS = "state/video-stats.json"
LESSONS = "state/lessons.md"
API = "https://www.googleapis.com/youtube/v3"
AGE_DAYS = 7


def _posted(history):
    """History rows that really went out (test runs have no links)."""
    return [h for h in history if h.get("links") and h.get("lane", "main") in ("main", "")]  # IG-only videos are not on YouTube


def _when(h):
    return dt.datetime.strptime(h["date"][:15], "%Y%m%d-%H%M%S").replace(tzinfo=dt.timezone.utc)


def _script_for(title):
    for p in glob.glob("queue/done/*.json") + glob.glob("queue/**/done/*.json", recursive=True):
        try:
            s = json.load(open(p))
        except Exception:
            continue
        if s.get("title") == title:
            return s
    return {}


def _find_video(key, title, posted_at, channel_id=""):
    """Our YouTube video id for this title: exact title, published within 2 days of the run."""
    params = {"part": "snippet", "q": f'"{title}"', "type": "video", "maxResults": 10, "key": key,
              "publishedAfter": (posted_at - dt.timedelta(days=1)).isoformat().replace("+00:00", "Z"),
              "publishedBefore": (posted_at + dt.timedelta(days=2)).isoformat().replace("+00:00", "Z")}
    if channel_id:
        params["channelId"] = channel_id
    r = requests.get(f"{API}/search", params=params, timeout=30)
    r.raise_for_status()
    for it in r.json().get("items", []):
        if it["snippet"]["title"].strip().lower() == title.strip().lower():
            return it["id"]["videoId"], it["snippet"]["channelId"]
    return None, None


def _stats(key, ids):
    r = requests.get(f"{API}/videos", params={"part": "statistics", "id": ",".join(ids), "key": key}, timeout=30)
    r.raise_for_status()
    return {v["id"]: {k: int(v["statistics"].get(k, 0)) for k in ("viewCount", "likeCount", "commentCount")}
            for v in r.json().get("items", [])}


def collect(cfg, history, now=None, log=print):
    """Fill state/video-stats.json for videos at least 7 days old. Returns the stats dict."""
    now = now or dt.datetime.now(dt.timezone.utc)
    data = json.load(open(STATS)) if os.path.exists(STATS) else {"channel_id": "", "videos": {}}
    key = os.environ.get("YOUTUBE_API_KEY")
    if not key:
        log("lessons: no YOUTUBE_API_KEY, skipped")
        return data
    channel_id = os.environ.get("YOUTUBE_CHANNEL_ID") or cfg.get("stats", {}).get("youtube_channel_id") \
        or data.get("channel_id", "")
    for h in _posted(history):
        title = h["title"]
        row = data["videos"].get(title)
        if (row and row.get("views") is not None) or now - _when(h) < dt.timedelta(days=AGE_DAYS):
            continue
        if not row or not row.get("youtube_id"):
            vid, ch = _find_video(key, title, _when(h), channel_id)
            if not vid:
                log(f"lessons: couldn't find '{title}' on YouTube yet")
                continue
            channel_id = channel_id or ch
            row = {"youtube_id": vid}
        st = _stats(key, [row["youtube_id"]]).get(row["youtube_id"])
        if not st:
            continue
        s = _script_for(title)
        row.update({"date": h["date"], "topic_type": h.get("topic_type", ""),
                    "hook_variant": h.get("hook_variant", "standard"), "lane": h.get("lane", "main"),
                    "hook": (s.get("scenes") or [{}])[0].get("narration", ""),
                    "views": st["viewCount"], "likes": st["likeCount"], "comments": st["commentCount"],
                    "measured": now.strftime("%Y-%m-%d")})
        data["videos"][title] = row
        log(f"lessons: {title}: {row['views']:,} views at 7 days")
    data["channel_id"] = channel_id
    os.makedirs("state", exist_ok=True)
    json.dump(data, open(STATS, "w"), indent=2)
    return data


def _avg_by(rows, field):
    groups = {}
    for r in rows:
        groups.setdefault(r.get(field) or "?", []).append(r["views"])
    return {k: (round(statistics.mean(v)), len(v)) for k, v in groups.items()}


def _distill(cfg, rows):
    """Ask Grok for <=3 GOLD lessons and 1 ANTI lesson from the best and worst videos."""
    if not os.environ.get("XAI_API_KEY") or len(rows) < 4:
        return []
    from . import grok
    n = max(1, len(rows) // 4)
    fmt = lambda r: f"- {r['views']:,} views | {r['topic_type']} | {r.get('hook_variant')} | title: {r['title']} | hook: {r['hook']}"
    user = ("Our channel's best videos at 7 days:\n" + "\n".join(fmt(r) for r in rows[:n]) +
            "\n\nOur worst:\n" + "\n".join(fmt(r) for r in rows[-n:]) +
            "\n\nWrite at most 3 lines starting 'GOLD:' (what the best share that the worst don't: topic, hook "
            "wording, title) and exactly 1 line starting 'ANTI:' (what to stop doing). Each under 25 words, "
            "concrete, only what the data shows. No other text.")
    text = grok.chat(cfg["models"].get("scout", "grok-4.7"), "You are a careful YouTube Shorts analyst.", user,
                     temperature=0.3)
    return [l.strip() for l in text.splitlines() if l.strip().startswith(("GOLD:", "ANTI:"))][:4]


def write(cfg, data, log=print):
    rows = [dict(r, title=t) for t, r in data["videos"].items() if r.get("views") is not None]
    if not rows:
        return False
    rows.sort(key=lambda r: -r["views"])
    med = statistics.median(r["views"] for r in rows) or 1
    lines = ["# Lessons from our own videos (7-day YouTube stats)",
             f"_Updated {dt.date.today()} from {len(rows)} videos. Median {round(med):,} views. "
             "Written by autochannel/lessons.py; don't edit by hand._", ""]
    learned = _distill(cfg, rows)
    if learned:
        lines += ["## Lessons"] + [f"- {l}" for l in learned] + [""]
    lines += ["## By topic desk (avg views, videos)"]
    lines += [f"- {k}: {v:,} ({n})" for k, (v, n) in sorted(_avg_by(rows, "topic_type").items(), key=lambda x: -x[1][0])]
    lines += ["", "## A/B hook variant (avg views, videos)"]
    lines += [f"- {k}: {v:,} ({n})" for k, (v, n) in sorted(_avg_by(rows, "hook_variant").items(), key=lambda x: -x[1][0])]
    lines += ["", "## Best and worst (views vs median)"]
    show = rows if len(rows) <= 10 else rows[:5] + rows[-5:]
    lines += [f"- {r['views'] / med:.1f}x | {r['views']:,} | {r['topic_type']} | {r['title']} | hook: \"{r['hook']}\""
              for r in show]
    open(LESSONS, "w").write("\n".join(lines[:60]) + "\n")
    log(f"lessons: wrote {LESSONS} ({len(rows)} videos)")
    return True


def main():
    cfg = yaml.safe_load(open("config.yaml"))
    history = json.load(open("history.json")) if os.path.exists("history.json") else []
    try:
        write(cfg, collect(cfg, history))
    except requests.RequestException as e:
        print(f"lessons: YouTube API error, skipped this time ({e})")


if __name__ == "__main__":
    main()
