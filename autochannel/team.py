"""The bot team: a CEO and five departments that hand work to each other.

Every bot reports to a shared board (state/team/). The dashboard reads it:
  state/team/status.json   who is doing what right now, plus the last run
  state/team/events.jsonl  the message log (last 400 lines kept)

Org chart
  CEO ............ opens each run, sets the brief, signs off before anything posts
  Operations ..... health checks, times every hand-off, flags slow or failing steps
  Management ..... queue, budget, owner commands (Telegram), picks queue vs fresh script
  Trends ......... world news, viral topics and conspiracy theories -> What If ideas
  Video Dev ...... script, fact check, voice, maps and edit
  Marketing ...... title, hashtags, captions per platform, then posts
"""
import datetime as dt
import json
import os
import time

DIR = os.path.join("state", "team")
BOTS = {
    "ceo": {"name": "CEO", "role": "Runs the company, sets each video's brief, final sign-off"},
    "ops": {"name": "Operations", "role": "Keeps every bot flowing evenly: health, timing, hand-offs"},
    "mgmt": {"name": "Management", "role": "Queue, budget, schedule and owner commands"},
    "trends": {"name": "Trends", "role": "World news channels, Earth monitors, YouTube/TikTok/Instagram trends, conspiracy theories"},
    "video": {"name": "Video Dev", "role": "Script, fact check, voice, maps and edit"},
    "mkt": {"name": "Marketing", "role": "Titles, hashtags, captions and posting"},
}
# Expected seconds per step; Operations flags anything slower than 2x.
EXPECTED = {"health": 5, "plan": 5, "trends": 120, "script": 120, "voice": 60, "visuals": 240,
            "edit": 240, "news": 60, "social": 180, "research": 240, "marketing": 30, "post": 90, "signoff": 5}


def _now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Team:
    def __init__(self, run_id, mode="live", enabled=True):
        self.enabled = enabled
        self.run_id = run_id
        os.makedirs(DIR, exist_ok=True)
        self.status_path = os.path.join(DIR, "status.json")
        self.log_path = os.path.join(DIR, "events.jsonl")
        old = {}
        if os.path.exists(self.status_path):
            try:
                old = json.load(open(self.status_path))
            except Exception:
                old = {}
        self.status = {
            "updated": _now(),
            "run": {"id": run_id, "mode": mode, "started": _now(), "state": "running",
                    "topic": "", "title": "", "steps": []},
            "bots": {k: {**b, "state": "idle", "doing": "", "last": "", "done": 0}
                     for k, b in BOTS.items()},
            "runs": old.get("runs", [])[-29:],
            "health": old.get("health", {}),
            "news": old.get("news", []),
            "news_sources": old.get("news_sources", {}),
            "social": old.get("social", {}),
        }
        for k, b in old.get("bots", {}).items():
            if k in self.status["bots"]:
                self.status["bots"][k]["done"] = b.get("done", 0)
        self._t0 = time.time()
        self._save()

    # -- board -------------------------------------------------------------
    def _save(self):
        if not self.enabled:
            return
        self.status["updated"] = _now()
        tmp = self.status_path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(self.status, f, indent=2)
        os.replace(tmp, self.status_path)

    def say(self, bot, text, to=None, kind="msg"):
        """A bot posts on the board (and in the run log). `to` makes it a hand-off."""
        ev = {"t": _now(), "run": self.run_id, "from": bot, "to": to, "kind": kind, "text": text}
        who = BOTS[bot]["name"] + (f" -> {BOTS[to]['name']}" if to else "")
        print(f"[{who}] {text}", flush=True)
        self.status["bots"][bot]["last"] = text
        if self.enabled:
            with open(self.log_path, "a") as f:
                f.write(json.dumps(ev) + "\n")
        self._save()

    def work(self, bot, step, doing):
        return _Step(self, bot, step, doing)

    def set(self, **kw):
        self.status["run"].update(kw)
        self._save()

    def finish(self, state, summary=""):
        r = self.status["run"]
        r.update(state=state, ended=_now(), seconds=round(time.time() - self._t0), summary=summary)
        for b in self.status["bots"].values():
            if b["state"] == "working":
                b["state"] = "idle"
        self.status["runs"].append({k: r.get(k) for k in
                                    ("id", "mode", "started", "ended", "state", "topic", "title", "seconds", "summary")})
        self.status["runs"] = self.status["runs"][-30:]
        self._save()
        self._trim()
        self._job_summary()

    def _trim(self, keep=400):
        if self.enabled and os.path.exists(self.log_path):
            lines = open(self.log_path).readlines()[-keep:]
            open(self.log_path, "w").writelines(lines)

    def _job_summary(self):
        """On GitHub, draw the run as a team report on the run's page."""
        path = os.environ.get("GITHUB_STEP_SUMMARY")
        if not path:
            return
        r = self.status["run"]
        out = [f"## What If Lab team report: {r['state']}", "", f"**{r.get('title') or r.get('topic') or 'No video'}**", "",
               "| Step | Bot | Time | Status |", "|---|---|---|---|"]
        for s in r["steps"]:
            out.append(f"| {s['step']} | {BOTS[s['bot']]['name']} | {s.get('seconds', '')} s | {s['state']} |")
        out += ["", "### Board", ""]
        if os.path.exists(self.log_path):
            for line in open(self.log_path).readlines()[-60:]:
                e = json.loads(line)
                if e["run"] == self.run_id:
                    to = f" → {BOTS[e['to']]['name']}" if e.get("to") else ""
                    out.append(f"- **{BOTS[e['from']]['name']}{to}:** {e['text']}")
        with open(path, "a") as f:
            f.write("\n".join(out) + "\n")


class _Step:
    def __init__(self, team, bot, step, doing):
        self.team, self.bot, self.step, self.doing = team, bot, step, doing

    def __enter__(self):
        t = self.team
        self.t0 = time.time()
        b = t.status["bots"][self.bot]
        b.update(state="working", doing=self.doing)
        self.rec = {"step": self.step, "bot": self.bot, "state": "working", "started": _now()}
        t.status["run"]["steps"].append(self.rec)
        t._save()
        return self

    def __exit__(self, exc_type, exc, tb):
        t = self.team
        secs = round(time.time() - self.t0, 1)
        b = t.status["bots"][self.bot]
        self.rec.update(seconds=secs, state="failed" if exc else "done")
        b.update(state="blocked" if exc else "idle", doing="")
        if not exc:
            b["done"] = b.get("done", 0) + 1
        t._save()
        if exc and exc_type not in (SystemExit, KeyboardInterrupt):
            t.say("ops", f"{BOTS[self.bot]['name']} failed at {self.step}: {str(exc)[:200]}", to="ceo", kind="alert")
        elif not exc:
            limit = EXPECTED.get(self.step, 60) * 2
            if secs > limit:
                t.say("ops", f"{self.step} took {secs:.0f} s (expected under {limit} s). Watching it.",
                      to=self.bot, kind="warn")
        return False


def health_check(team, cfg, history, args):
    """Operations: is everyone able to do their job before the CEO starts a video?"""
    issues, ok = [], []
    paid = cfg.get("mode", "paid") != "free" and not args.dry_run
    need = ["XAI_API_KEY"] if paid else []
    if paid and not args.no_post:
        pub = cfg.get("publish", {})
        if pub.get("service", "uploadpost") == "uploadpost":
            need += ["UPLOADPOST_API_KEY", "UPLOADPOST_USER"]
        else:  # direct: each platform's own API, only for the platforms this lane posts to
            lane = (cfg.get("lanes") or {}).get(getattr(args, "lane", "main"), {})
            wanted = lane.get("platforms") or ["youtube", "tiktok", "instagram"]
            if os.environ.get("PLATFORMS"):
                wanted = [p.strip().lower() for p in os.environ["PLATFORMS"].split(",") if p.strip()]
            keys = {"youtube": ["YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"],
                    "instagram": ["IG_USER_ID", "IG_PAGE_ID", "IG_ACCESS_TOKEN"],
                    "tiktok": ["TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "TIKTOK_REFRESH_TOKEN"]}
            ready = [p for p in wanted if pub.get(p) and all(os.environ.get(k) for k in keys.get(p, ["-"]))]
            if not ready:  # post wherever keys exist; a platform without keys is reported after posting
                need += [k for p in wanted if pub.get(p) for k in keys.get(p, [])]
    missing = [k for k in need if not os.environ.get(k)]
    if missing:
        issues.append("missing secrets: " + ", ".join(missing))
    else:
        ok.append("keys")
    if os.system("ffmpeg -version > /dev/null 2>&1") != 0:
        issues.append("ffmpeg not installed")
    else:
        ok.append("ffmpeg")
    import glob
    q = len(glob.glob("queue/*.json"))
    recent = team.status["runs"][-5:]
    fails = sum(1 for r in recent if r.get("state") == "failed")
    if fails >= 3:
        issues.append(f"{fails} of the last 5 runs failed")
    team.status["health"] = {"checked": _now(), "ok": ok, "issues": issues, "queue": q,
                             "recent_failures": fails, "score": max(0, 100 - 30 * len(issues) - 10 * fails)}
    team._save()
    return issues, q
