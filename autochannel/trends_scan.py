"""Trends department on its own: scan the news desk and social desk without making a video.

Runs from .github/workflows/trends.yml every few hours so the Trends board and the
dashboard stay fresh between videos. Nothing is posted.

  python -m autochannel.trends_scan
"""
import datetime as dt
import os

import yaml


def desks_run(team, cfg, force=False):
    from . import news, social
    with team.work("trends", "news", "Scanning world news channels and Earth monitors"):
        board, counts = news.today(cfg, log=lambda m: None, force=force)
    ok = sum(1 for c in counts.values() if isinstance(c, int))
    team.status["news"] = [{k: g.get(k) for k in ("title", "score", "region", "sources", "lat", "lon", "link", "kind")}
                           for g in board[:12]]
    team.status["news_sources"] = counts
    top = board[0]["title"] if board else "nothing big today"
    team.say("trends", f"News desk: {ok}/{len(counts)} sources read, {len(board)} stories that could change "
             f"the planet. Biggest: {top[:110]}", to="ceo")
    from . import countries
    filed = countries.update_from_news(board)
    if filed:
        team.say("trends", f"Filed {filed} news stories into the country fact database.", to="mgmt")
    social_force = force and dt.datetime.now(dt.timezone.utc).hour in cfg.get("social", {}).get("refresh_hours_utc", [12, 0])
    with team.work("trends", "social", "Checking what's trending on YouTube, TikTok and Instagram"):
        soc = social.today(cfg, log=lambda m: None, force=social_force)
    team.status["social"] = {"youtube": soc.get("youtube", [])[:10],
                             "tiktok_instagram": soc.get("tiktok_instagram", [])[:12], "notes": soc.get("notes", {})}
    team.say("trends", "Social desk: " + "; ".join(f"{k} {v}" for k, v in soc.get("notes", {}).items()), to="ceo")
    desks = ("NEWS DESK (scored for Earth impact):\n" + news.board_text(board)
             + "\n\nSOCIAL DESK (trending on YouTube, TikTok, Instagram):\n" + social.board_text(soc))
    os.makedirs("state", exist_ok=True)
    with open("state/trends-board.md", "w") as f:
        f.write(f"# Trends board {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC\n\n"
                "Read by the daily script task and the Trend Scout. Higher score = bigger effect on the planet.\n\n"
                + desks + "\n")
    team._save()
    return desks


def main():
    from .team import Team
    cfg = yaml.safe_load(open("config.yaml"))
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M%S")
    team = Team(stamp, "trends scan (no video)")
    team.say("ceo", "Trends, refresh the board between videos.", to="trends")
    try:
        desks_run(team, cfg, force=True)
        from . import countries
        n = int(cfg.get("countries", {}).get("research_per_scan", 2))
        if n:
            with team.work("trends", "research", f"Researching new facts for {n} countries"):
                added = countries.research(cfg, n, log=print)
            st = countries.stats()
            team.say("trends", f"Added {added} new country facts. Database: {st['countries']} countries, "
                     f"{st['facts']} facts, {st['news']} news stories.", to="ceo")
    except Exception as e:
        team.finish("failed", f"trends scan failed: {str(e)[:100]}")
        raise
    team.say("trends", "Board refreshed. Video Dev and the script writer will use it next.", to="video")
    team.finish("done", "Trends board refreshed")


if __name__ == "__main__":
    main()
