"""Reel Scout: watches reels so the Writer and the video bots learn what works.

Two inputs:
  1. Reels and YouTube videos the owner sends (long videos too: up to 24 frames at scene changes, the
     video's own captions first, speech-to-text only when there are none): paste a link to the Telegram bot (or /reel <link>), or start the
     "Reel Scout" workflow by hand with a link. Links wait in state/reels/inbox.json.
  2. Watched accounts (config reel_scout.accounts, e.g. pubity, luxury): their reels from the last
     30 days, fetched with Apify's Instagram reel scraper (APIFY_TOKEN secret).

The 5-step loop (our own rebuild of the "channel to playbook" idea; nothing third-party installed):
  1. Collect: per account, find the outliers (views vs that account's median) and a few flops.
  2. Break down: download each reel once, transcribe it (ElevenLabs Scribe), count the cuts (ffmpeg),
     and have Grok vision read 8 frames + the transcript: hook, pacing, on-screen text, captions, CTA.
     Saved per reel in state/reels/breakdowns/<id>.json, so no reel is ever paid for twice.
  3. Patterns: Grok compares outliers against flops and owner picks.
  4. Playbook: rules written for What If Lab's format -> state/reel-playbook.md.
  5. Eval: a quarter of the reels are held back. A judge reads only the playbook and guesses, for each
     held-back pair from the same account, which reel was the outlier. A new playbook replaces the old
     one only if it guesses at least as well (and better than no playbook). Scores in state/reels/eval.json.

The Writer and the Checker read state/reel-playbook.md (see playbook_prompt()).

    python -m autochannel.reels                 # daily, from .github/workflows/reels.yml
    python -m autochannel.reels --url <link>    # add one reel and run
"""
import argparse
import base64
import datetime as dt
import glob
import hashlib
import json
import os
import re
import shutil
import statistics
import subprocess
import tempfile

import requests
import yaml

DIR = "state/reels"
INBOX = f"{DIR}/inbox.json"
SEEN = f"{DIR}/seen.json"
BREAKDOWNS = f"{DIR}/breakdowns"
EVAL = f"{DIR}/eval.json"
PLAYBOOK = "state/reel-playbook.md"
APIFY = "https://api.apify.com/v2/acts/{actor}/run-sync-get-dataset-items"
LINK = re.compile(r"https?://(?:www\.)?(?:instagram\.com/(?:reel|reels|p)/[\w-]+|tiktok\.com/\S+|vm\.tiktok\.com/\S+|"
                  r"(?:m\.)?youtube\.com/(?:shorts/[\w-]+|watch\?\S+)|youtu\.be/[\w-]+)\S*", re.I)


# ---------- small helpers ----------

def _load(path, default):
    try:
        return json.load(open(path))
    except Exception:
        return default


def _save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    json.dump(data, open(path, "w"), indent=2)


def reel_id(url):
    m = re.search(r"/(?:reel|reels|p|shorts)/([\w-]+)", url) or re.search(r"/video/(\d+)", url) or \
        re.search(r"[?&]v=([\w-]{6,})", url) or re.search(r"youtu\.be/([\w-]+)", url)
    return m.group(1) if m else hashlib.sha1(url.encode()).hexdigest()[:12]


def held_out(rid, share=0.25):
    """Same answer every run: about a quarter of reels are kept for the eval and never shown to the writer."""
    return int(hashlib.sha1(rid.encode()).hexdigest(), 16) % 100 < share * 100


def find_links(text):
    return [m.group(0).rstrip(").,") for m in LINK.finditer(text or "")]


def add_to_inbox(url, source="telegram", note=""):
    inbox = _load(INBOX, [])
    if any(reel_id(r["url"]) == reel_id(url) for r in inbox):
        return False
    inbox.append({"url": url, "source": source, "note": note, "added": dt.datetime.utcnow().strftime("%Y-%m-%d")})
    _save(INBOX, inbox)
    return True


# ---------- step 1: collect ----------

def _apify(actor, body, log):
    token = os.environ.get("APIFY_TOKEN")
    if not token:
        log("reels: no APIFY_TOKEN, can't list Instagram accounts (owner links via yt-dlp still work)")
        return []
    r = requests.post(APIFY.format(actor=actor), params={"token": token, "timeout": 240},
                      json=body, timeout=300)
    if not r.ok:
        log(f"reels: Apify {actor} failed ({r.status_code} {r.text[:120]})")
        return []
    return r.json()


def _row(it, source):
    url = it.get("url") or f"https://www.instagram.com/reel/{it.get('shortCode')}/"
    return {"id": it.get("shortCode") or reel_id(url), "url": url, "source": source,
            "account": it.get("ownerUsername") or it.get("profileUsername") or "",
            "caption": (it.get("caption") or "")[:1500],
            "views": int(it.get("videoPlayCount") or it.get("videoViewCount") or 0),
            "likes": int(it.get("likesCount") or 0), "comments": int(it.get("commentsCount") or 0),
            "posted": (it.get("timestamp") or "")[:10], "seconds": it.get("videoDuration"),
            "video_url": it.get("videoUrl") or ""}


def account_reels(cfg, account, log=print):
    sc = cfg.get("reel_scout", {})
    items = _apify(sc.get("apify_actor", "apify~instagram-reel-scraper"),
                   {"username": [account], "resultsLimit": sc.get("reels_per_account", 24),
                    "onlyPostsNewerThan": f"{sc.get('window_days', 30)} days", "skipPinnedPosts": True}, log)
    return [_row(it, f"account:{account}") for it in items if it.get("videoUrl") or it.get("url")]


def pick(rows, cfg):
    """Outliers (>= outlier_ratio x the account median) plus the weakest reels, to compare against."""
    sc = cfg.get("reel_scout", {})
    rows = [r for r in rows if r["views"]]
    if len(rows) < 4:
        return rows
    med = statistics.median(r["views"] for r in rows) or 1
    for r in rows:
        r["ratio"] = round(r["views"] / med, 2)
    rows.sort(key=lambda r: -r["views"])
    top = [r for r in rows if r["ratio"] >= sc.get("outlier_ratio", 1.5)][: sc.get("outliers_per_account", 4)]
    flops = rows[-sc.get("flops_per_account", 2):]
    for r in top:
        r["label"] = "outlier"
    for r in flops:
        r["label"] = "flop"
    return top + [f for f in flops if f not in top]


def inbox_reels(cfg, log=print):
    """Owner links: Instagram goes through Apify (gives views + video), others through yt-dlp later."""
    out = []
    for item in _load(INBOX, []):
        url, rid = item["url"], reel_id(item["url"])
        row = {"id": rid, "url": url, "source": "owner", "label": "owner_pick", "note": item.get("note", ""),
               "account": "", "caption": "", "views": 0, "likes": 0, "comments": 0, "video_url": ""}
        if "instagram.com" in url and os.environ.get("APIFY_TOKEN"):
            got = _apify(cfg.get("reel_scout", {}).get("apify_post_actor", "apify~instagram-scraper"),
                         {"directUrls": [url], "resultsType": "posts", "resultsLimit": 1}, log)
            if got:
                row.update({k: v for k, v in _row(got[0], "owner").items() if v})
                row["id"], row["label"] = rid, "owner_pick"
        out.append(row)
    return out


# ---------- step 2: break down one reel ----------

def _run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def download(row, folder):
    path = os.path.join(folder, "reel.mp4")
    if row.get("video_url"):
        r = requests.get(row["video_url"], timeout=120, headers={"User-Agent": "Mozilla/5.0"})
        if r.ok and len(r.content) > 50_000:
            open(path, "wb").write(r.content)
            return path
    if shutil.which("yt-dlp"):
        # YouTube: also grab the video's own captions (free, better than speech-to-text); 720p max
        _run(["yt-dlp", "-q", "--no-playlist", "-f", "bv*[height<=720][ext=mp4]+ba[ext=m4a]/b[height<=720]/best",
              "--merge-output-format", "mp4", "--write-subs", "--write-auto-subs", "--sub-langs", "en.*,en",
              "--sub-format", "vtt", "-o", path, row["url"]], timeout=900)
        if os.path.exists(path):
            return path
    return None


def captions(folder):
    """Text of the video's own captions, if yt-dlp found any (YouTube). Returns (text, [(word, start)])."""
    subs = sorted(glob.glob(os.path.join(folder, "*.vtt")), key=lambda p: ("orig" not in p, "auto" in p))
    if not subs:
        return "", []
    words, seen_lines = [], []
    for block in open(subs[0], encoding="utf-8", errors="ignore").read().split("\n\n"):
        m = re.search(r"(\d+):(\d+):([\d.]+) -->", block)
        if not m:
            continue
        start = round(int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)), 1)
        for line in block.split("\n")[1:]:
            line = re.sub(r"<[^>]+>", "", line).strip()
            if line and line not in seen_lines[-3:]:   # auto captions repeat the previous line
                seen_lines.append(line)
                words += [(w, start) for w in line.split()]
    return " ".join(w for w, _ in words), words


def probe_seconds(path):
    out = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]).stdout
    try:
        return float(out.strip())
    except ValueError:
        return 0.0


def cut_times(path, threshold=0.3):
    """Times (s) where the picture changes hard = edits. Pacing = cuts per second."""
    err = _run(["ffmpeg", "-hide_banner", "-i", path, "-vf", f"select='gt(scene,{threshold})',showinfo",
                "-an", "-f", "null", "-"], timeout=300).stderr
    return [round(float(t), 2) for t in re.findall(r"pts_time:([\d.]+)", err)]


def frames(path, seconds, folder, n=8, cuts=None):
    """Frames at 0.3 s, 1.5 s, 3 s (the hook), then spread over the rest. Long videos (over 90 s) get up to
    24 frames, taken just after scene changes where there are enough of them (idea from claude-video, MIT)."""
    if seconds > 90:
        n = 24
        after = [c + 0.4 for c in (cuts or []) if c > 4]
        if len(after) >= n - 3:
            step = len(after) / (n - 3)
            times = [0.3, 1.5, 3.0] + [after[int(i * step)] for i in range(n - 3)]
        else:
            times = [0.3, 1.5, 3.0] + [3.0 + (seconds - 3.5) * i / (n - 3) for i in range(1, n - 2)]
    else:
        times = [0.3, 1.5, 3.0] + [3.0 + (seconds - 3.5) * i / (n - 3) for i in range(1, n - 2)]
    out = []
    for i, t in enumerate(t for t in times if t < max(seconds - 0.2, 0.4)):
        f = os.path.join(folder, f"f{i}.jpg")
        _run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", path, "-frames:v", "1",
              "-vf", "scale=432:-2", "-q:v", "4", f])
        if os.path.exists(f):
            out.append((round(t, 1), f))
    return out


def transcribe(path, folder):
    """ElevenLabs Scribe speech-to-text. Returns (text, [(word, start), ...]) or ('', [])."""
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        return "", []
    mp3 = os.path.join(folder, "a.mp3")
    _run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-vn", "-ac", "1", "-b:a", "64k", "-t", "1800", mp3])
    if not os.path.exists(mp3):
        return "", []  # no audio track
    try:
        r = requests.post("https://api.elevenlabs.io/v1/speech-to-text", headers={"xi-api-key": key},
                          data={"model_id": "scribe_v2", "timestamps_granularity": "word", "tag_audio_events": "true"},
                          files={"file": open(mp3, "rb")}, timeout=300)
        r.raise_for_status()
        js = r.json()
        words = [(w["text"], w.get("start")) for w in js.get("words", []) if w.get("type") == "word"]
        return js.get("text", ""), words
    except Exception as e:
        print(f"reels: transcript failed ({str(e)[:100]})")
        return "", []


BREAKDOWN_FIELDS = """{
 "hook_spoken": "exact words said in the first 3 s, or '' if none",
 "hook_on_screen": "exact text on screen in the first 3 s, or ''",
 "hook_visual": "what the viewer SEES in the first second",
 "hook_type": "one of: shock-claim, question, number, curiosity-gap, relatable, visual-only, challenge, list, other",
 "format": "e.g. voiceover explainer, text-on-video meme, talking head, slideshow, POV, ranking",
 "voice": "narrator / none / talking person / trending audio; tone in 3 words",
 "on_screen_text": "font look, size, colour, position, how often it changes",
 "pacing": "how fast it moves and where it slows down",
 "structure": ["beat 1", "beat 2", "..."],
 "ending": "how it ends: twist, loop back to the start, CTA, cliffhanger",
 "cta": "any call to action, in the video or caption",
 "caption_style": "length, emojis, question to the audience, number of hashtags",
 "caption_first_125": "what the first 125 characters (shown before '... more') do: hook, keyword, CTA?",
 "why_it_works": "2 sentences, concrete",
 "steal_for_what_if_lab": "one move we could use in a map/world-facts Short with a narrator, without copying the content"
}"""


def breakdown(cfg, row, log=print):
    """Watch one reel. Returns the breakdown dict, or None if it couldn't be downloaded."""
    from . import grok
    with tempfile.TemporaryDirectory() as tmp:
        path = download(row, tmp)
        if not path:
            log(f"reels: couldn't download {row['url']}")
            return None
        secs = probe_seconds(path)
        cuts = cut_times(path)
        text, words = captions(tmp)
        if not text:
            text, words = transcribe(path, tmp)
        shots = frames(path, secs, tmp, cuts=cuts)
        timed = " ".join(f"[{s:.1f}]{w}" if s is not None and i % 6 == 0 else w
                         for i, (w, s) in enumerate(words)) or text or "(no speech)"
        content = []
        for t, f in shots:
            b64 = base64.b64encode(open(f, "rb").read()).decode()
            content += [{"type": "text", "text": f"Frame at {t}s:"},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}", "detail": "low"}}]
        content.append({"type": "text", "text": (
            f"This is a {secs:.0f}-second {'video' if secs > 90 else 'reel'} from @{row.get('account') or 'unknown'} "
            f"({row.get('views', 0):,} views, {row.get('ratio', '?')}x the account's median).\n"
            f"Hard cuts at: {cuts[:60]} ({len(cuts)} cuts, {len(cuts) / max(secs, 1):.2f} per second)\n"
            f"Transcript with [seconds]: {timed[:4000 if secs <= 90 else 14000]}\nCaption: {row.get('caption', '')[:800]}\n\n"
            "Break down how this reel is made, from the frames, the transcript and the cut times. "
            "Report only what you can see or hear; write '' when unsure. Return only JSON:\n" + BREAKDOWN_FIELDS)})
        r = requests.post(f"{grok.API}/chat/completions", headers=grok._headers(), timeout=300, json={
            "model": cfg["models"].get("vision", "grok-4.3"), "temperature": 0.2,
            "messages": [{"role": "user", "content": content}]})
        r.raise_for_status()
        raw = r.json()["choices"][0]["message"]["content"]
        m = re.search(r"\{.*\}", raw, re.S)
        bd = json.loads(m.group(0) if m else raw)
    bd.update({k: row.get(k) for k in ("id", "url", "source", "account", "views", "ratio", "label", "posted", "note")})
    bd.update({"seconds": round(secs, 1), "cuts": len(cuts), "cuts_per_sec": round(len(cuts) / max(secs, 1), 2),
               "transcript": text[:3000], "caption": row.get("caption", "")[:800],
               "held_out": held_out(row["id"]), "watched": dt.date.today().isoformat()})
    return bd


# ---------- steps 3-4: patterns -> playbook ----------

def _brief(b):
    keys = ("hook_spoken", "hook_on_screen", "hook_visual", "hook_type", "format", "voice", "on_screen_text",
            "pacing", "structure", "ending", "cta", "caption_style", "caption_first_125", "why_it_works",
            "steal_for_what_if_lab")
    head = f"[{b.get('label')}] @{b.get('account') or 'owner'} {b.get('views') or 0:,} views " \
           f"({b.get('ratio', '?')}x median), {b.get('seconds')}s, {b.get('cuts_per_sec')} cuts/s"
    return head + "\n" + "\n".join(f"  {k}: {b.get(k)}" for k in keys if b.get(k))


def write_playbook(cfg, train):
    from . import grok
    ch = cfg["channel"]
    user = (
        f"Our channel: {cfg['channel']['name']}. {ch['niche']}\nOur format: {ch.get('format', '')}\n"
        f"Never: {ch['avoid']}\n\n"
        f"Breakdowns of {len(train)} reels (outliers beat their account's median; flops are the same accounts' "
        "weakest; owner_pick = reels our owner sent because he likes them):\n\n"
        + "\n\n".join(_brief(b) for b in train)[:24000] +
        "\n\nWrite our playbook in Markdown, max 45 lines, with these sections:\n"
        "## Hooks (first 3 seconds)  ## Pacing and cuts  ## On-screen text  ## Structure and ending\n"
        "## Captions and CTA  ## Don't (what the flops do)  ## Hooks that worked (5 real examples, verbatim, with views)\n"
        "Each rule: one line, concrete (numbers: seconds, words, cuts per second), and says WHAT outliers do that "
        "flops don't. Translate every rule to our format (narrated map/world-facts Shorts, no real people, no "
        "trending audio): it must be usable by a script writer and a video editor. Caption rules must respect Instagram's limits: at most 5 hashtags, the hook and one search keyword in the first 125 characters, one call to action. Owner picks count as strong "
        "taste signals. Don't copy anyone's content or jokes. No intro, no closing text.")
    return grok.chat(cfg["models"].get("scout", "grok-4.7"), "You are a precise short-form video analyst.", user,
                     temperature=0.3).strip()


# ---------- step 5: eval ----------

def eval_pairs(test):
    """(outlier, flop) pairs from the same account, both held back from the writer."""
    by = {}
    for b in test:
        by.setdefault(b.get("account") or "?", []).append(b)
    pairs = []
    for rows in by.values():
        tops = [b for b in rows if b.get("label") == "outlier"]
        flops = [b for b in rows if b.get("label") == "flop"]
        pairs += list(zip(tops, flops))
    return pairs


def _desc(b):
    keys = ("hook_spoken", "hook_on_screen", "hook_visual", "hook_type", "format", "pacing", "ending", "caption_style")
    return f"{b.get('seconds')}s, {b.get('cuts_per_sec')} cuts/s\n" + "\n".join(f"  {k}: {b.get(k)}" for k in keys)


def score(cfg, playbook, pairs):
    """Share of pairs where a judge using only this playbook picks the real outlier (0-1)."""
    from . import grok
    if not pairs:
        return None
    right = 0
    for top, flop in pairs:
        swap = int(hashlib.sha1((top["id"] + flop["id"]).encode()).hexdigest(), 16) % 2 == 1
        a, b = (flop, top) if swap else (top, flop)
        ans = grok.chat(cfg["models"].get("ideas", "grok-4.3"), "You judge short-form videos. Answer with A or B only.",
                        (f"Use ONLY this playbook:\n{playbook}\n\n" if playbook else "") +
                        f"Two reels from the same account. Which got far more views?\n\nA: {_desc(a)}\n\nB: {_desc(b)}",
                        temperature=0).strip().upper()[:1]
        right += (ans == "B") == swap
    return round(right / len(pairs), 3)


# ---------- the run ----------

def all_breakdowns():
    return [_load(p, {}) for p in sorted(glob.glob(f"{BREAKDOWNS}/*.json"))]


def run(cfg, log=print):
    sc = cfg.get("reel_scout", {})
    if not sc.get("enabled", True):
        log("reels: reel_scout.enabled is false, skipped")
        return
    if not os.environ.get("XAI_API_KEY"):
        log("reels: no XAI_API_KEY, skipped")
        return
    seen = _load(SEEN, {})
    todo = inbox_reels(cfg, log)
    for acct in sc.get("accounts", []):
        todo += pick(account_reels(cfg, acct, log), cfg)
    watched = 0
    for row in todo:
        if row["id"] in seen or watched >= sc.get("max_new_per_run", 12):
            continue
        try:
            bd = breakdown(cfg, row, log)
        except Exception as e:
            log(f"reels: breakdown failed for {row['url']} ({str(e)[:120]})")
            continue
        if not bd and row.get("source") == "owner":
            fails = _load(f"{DIR}/failed.json", {})
            fails[row["id"]] = fails.get(row["id"], 0) + 1
            _save(f"{DIR}/failed.json", fails)
            if fails[row["id"]] >= 2:
                seen[row["id"]] = "failed"
                log(f"reels: gave up on {row['url']} after 2 tries")
        if bd:
            _save(f"{BREAKDOWNS}/{row['id']}.json", bd)
            seen[row["id"]] = bd["watched"]
            watched += 1
            log(f"reels: watched {row['url']} [{bd.get('label')}] hook: {bd.get('hook_spoken') or bd.get('hook_on_screen')}")
    _save(SEEN, seen)
    # owner links are done once watched (or once they fail twice)
    _save(INBOX, [i for i in _load(INBOX, []) if reel_id(i["url"]) not in seen])

    cutoff = (dt.date.today() - dt.timedelta(days=sc.get("window_days", 30))).isoformat()
    recent = [b for b in all_breakdowns() if b.get("label") == "owner_pick" or (b.get("posted") or b.get("watched", "")) >= cutoff]
    train = [b for b in recent if not b.get("held_out") or b.get("label") == "owner_pick"]
    test = [b for b in recent if b.get("held_out") and b.get("label") != "owner_pick"]
    if watched == 0 and os.path.exists(PLAYBOOK):
        log("reels: nothing new watched, playbook unchanged")
        return
    if len(train) < sc.get("min_reels", 6):
        log(f"reels: {len(train)} reels watched so far, need {sc.get('min_reels', 6)} before writing a playbook")
        return
    new = write_playbook(cfg, train)
    old = open(PLAYBOOK).read().split("\n---\n", 1)[-1] if os.path.exists(PLAYBOOK) else ""
    pairs = eval_pairs(test)
    ev = _load(EVAL, {"history": []})
    s_new, s_old, s_none = score(cfg, new, pairs), score(cfg, old, pairs) if old else None, score(cfg, "", pairs)
    keep_new = s_new is None or len(pairs) < sc.get("min_eval_pairs", 3) or \
        (s_new >= (s_old if s_old is not None else 0) and s_new >= (s_none or 0))
    ev["history"].append({"date": dt.date.today().isoformat(), "pairs": len(pairs), "new": s_new, "current": s_old,
                          "no_playbook": s_none, "kept": "new" if keep_new else "current", "train_reels": len(train)})
    ev["history"] = ev["history"][-60:]
    _save(EVAL, ev)
    if not keep_new:
        log(f"reels: new playbook scored {s_new} vs current {s_old} (no playbook {s_none}) on {len(pairs)} pairs, kept current")
        return
    head = (f"# Reel playbook\n_Updated {dt.date.today()} by Reel Scout (autochannel/reels.py) from {len(train)} reels "
            f"({', '.join('@' + a for a in sc.get('accounts', []))} + owner picks, last {sc.get('window_days', 30)} days). "
            f"Eval: picks the real outlier in {s_new if s_new is not None else 'n/a'} of {len(pairs)} held-back pairs "
            f"(no playbook: {s_none if s_none is not None else 'n/a'}). Don't edit by hand._\n")
    os.makedirs("state", exist_ok=True)
    open(PLAYBOOK, "w").write(head + "\n---\n" + new + "\n")
    log(f"reels: wrote {PLAYBOOK} (eval {s_new} on {len(pairs)} pairs)")


def playbook_prompt():
    """What the Writer and the Checker add to their prompt."""
    if not os.path.exists(PLAYBOOK):
        return ""
    return ("What top reels in our space do (from Reel Scout; use the rules that fit our format, never copy "
            "content):\n" + open(PLAYBOOK).read().split("\n---\n", 1)[-1][:3500] + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", action="append", default=[], help="a reel link to watch (can repeat)")
    args = ap.parse_args()
    cfg = yaml.safe_load(open("config.yaml"))
    for u in args.url:
        for link in find_links(u) or [u.strip()]:
            add_to_inbox(link, source="manual")
    try:
        from . import telegram
        history = _load("history.json", [])
        telegram.process_commands(history)  # also picks up reel links sent to the bot
    except Exception as e:
        print(f"reels: Telegram check skipped ({str(e)[:80]})")
    run(cfg)


if __name__ == "__main__":
    main()
