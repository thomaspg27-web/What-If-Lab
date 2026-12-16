"""Quick checks on a script JSON before it goes in the queue (no API calls, free).

    python -m autochannel.script_lint queue/016-something.json [more.json ...]

Exits 1 if a script has a hard problem (FAIL). WARN lines are worth fixing but don't block.
The core rule is the owner's LOOP CHAIN (2026-12-16, SCRIPT_GUIDE.md): every scene carries a "loop"
beat, line 1 opens a question, each question closes 3-8 s later and the close opens the next one,
3-4 loops, one time jump, a reveal that reframes the video, a tag line, then "Follow or ...".
No 3-second stretch may pass without an open question. 70-80 words in 26-30 s.
Other rules adapted from fahniazz/claude-shorts-skills (MIT): no filler, and never reuse the hook
or closing frame of the last 3 videos.
"""
import glob
import json
import os
import re
import sys

# The old fixed sign-off. Loop-chain scripts end on their own "Follow or ..." line instead; this is only
# stripped from older queued scripts when comparing endings.
SIGN_OFF = "If you want to learn more about the world, hit the follow button."

# Loop chain (owner, 2026-12-16). Each scene's "loop" beat says what it does to the open question.
BEATS = ("opens", "closes_opens", "keeps_open", "closes", "reveal", "tag", "follow")
OPENING = ("opens", "closes_opens")
CLOSING = ("closes_opens", "closes", "reveal")
WPS = 2.7            # 70-80 words in 26-30 s, after the voice tempo
WORDS_MIN, WORDS_MAX = 70, 80
FOLLOW = re.compile(r"(?i)^\s*follow\b.*\bor\b")
TIME_JUMP = re.compile(r"(?i)\b(later|afterwards|after (that|\d+|a|an|one|two|three|ten)\b|\d[\d,]* times\b|"
                       r"(once|twice|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
                       r"hundred|thousand|million) times\b|years? on\b|by (sunrise|morning|night|day \d+|year \d+))")

# Size or hype words with no number behind them, and common AI tells.
FILLER = [
    "tons of", "super ", "incredibly", "insanely", "mind-blowing", "mind blowing", "you won't believe",
    "unbelievable", "game-changer", "game changer", "delve", "literally", "absolutely", "truly",
    "fascinating", "amazing", "stunning", "massive amounts", "huge amounts", "a lot of", "so many",
    "in this video", "let's dive", "buckle up", "stay tuned", "like and subscribe",
]


def words(text):
    return re.findall(r"[A-Za-z0-9][A-Za-z0-9'’,.%-]*", text or "")


def _frame(text, n=4):
    """The opening frame of a line: its first n words after "What if", lower case, no punctuation.
    ("What if" is the brand, so it doesn't count as a repeat on its own.)"""
    ws = [w.lower().strip(".,!?'’") for w in words(text)]
    if ws[:2] == ["what", "if"]:
        ws = ws[2:]
    return " ".join(ws[:n])


def _ending(script):
    """The closing line used for anti-repeat checks: the reveal in a loop-chain script, else the last
    line without the old sign-off."""
    scenes = script.get("scenes") or [{}]
    for s in scenes:
        if s.get("loop") == "reveal":
            return s.get("narration", "").strip()
    return scenes[-1].get("narration", "").replace(SIGN_OFF, "").strip()


def seconds(text):
    return len(words(text)) / WPS


def loop_chain(scenes):
    """Check the owner's loop chain. Returns (fails, warns)."""
    fails, warns = [], []
    beats = [s.get("loop", "") for s in scenes]
    missing = [i for i, b in enumerate(beats, 1) if b not in BEATS]
    if missing:
        return [f"scenes {missing} have no valid \"loop\" beat (one of {', '.join(BEATS)}); "
                "write the script as open -> close pairs"], []
    if beats[0] != "opens":
        fails.append("loop 1 must open in line 1 (scene 1 loop = \"opens\")")
    n_loops = sum(b in OPENING for b in beats)
    if not 3 <= n_loops <= 5:
        fails.append(f"{n_loops} loops; the chain needs 3 to 4")
    elif n_loops == 5:
        warns.append("5 loops; the chain is 3 to 4, each bigger or weirder (re-asking the same question is keeps_open)")
    if beats.count("reveal") != 1:
        fails.append(f"needs exactly one reveal (found {beats.count('reveal')})")
    else:
        r = beats.index("reveal")
        if r + 1 >= len(beats) or beats[r + 1] != "tag":
            fails.append("the tag line must come right after the reveal")
        if any(b in OPENING for b in beats[r:]):
            fails.append("no new loop may open after the reveal")
    if beats[-1] != "follow":
        fails.append("last scene must be the \"Follow or ...\" line (loop = \"follow\")")
    if beats.count("tag") > 1 or beats.count("follow") > 1:
        fails.append("only one tag line and one follow line")
    if beats[-1] == "follow" and not FOLLOW.match(scenes[-1].get("narration", "")):
        fails.append(f"last line must read \"Follow or ...\" tied to the joke: \"{scenes[-1].get('narration', '')}\"")

    # Timing: each open closes 3-8 s later, and no 3-second stretch without an open question.
    t, open_at, closed_since, end_of_chain = 0.0, None, None, False
    for i, (s, b) in enumerate(zip(scenes, beats), 1):
        d = seconds(s.get("narration", ""))
        if b in ("reveal", "tag", "follow"):
            end_of_chain = True
        if not end_of_chain and open_at is None and b not in OPENING:
            closed_since = t if closed_since is None else closed_since
            gap = t + d - closed_since
            if gap >= 3:
                fails.append(f"scene {i}: about {gap:.0f} s with no open question; open the next loop sooner")
                closed_since = t + d  # report each gap once
        if b in CLOSING:
            if open_at is None and b != "reveal":
                fails.append(f"scene {i} closes a loop but none is open")
            elif open_at is not None:
                wait = t + d - open_at
                if wait > 10:
                    fails.append(f"scene {i}: the loop opened about {wait:.0f} s earlier; close it within 3-8 s")
                elif not 2.5 <= wait <= 8.5:
                    warns.append(f"scene {i}: loop closes about {wait:.0f} s after it opened (aim 3-8 s)")
            open_at = None
        t += d
        if b in OPENING:
            open_at, closed_since = t, None
    if open_at is not None:
        fails.append("a loop is still open at the end; the reveal must close it")

    pre = [s.get("narration", "") for s, b in zip(scenes, beats) if b not in ("tag", "follow")]
    if not any(TIME_JUMP.search(n) for n in pre):
        warns.append("no time jump (\"40 minutes later\", \"11 times\"); the chain needs one")
    for i, (s, b) in enumerate(zip(scenes, beats), 1):
        if b not in ("reveal", "tag", "follow") and len(words(s.get("narration", ""))) < 4:
            warns.append(f"scene {i} is a slow fragment; use run-on sentences: \"{s.get('narration', '')}\"")
    return fails, warns


def recent_scripts(skip_path="", n=3):
    """The last n scripts written before this one (queue + done), newest first."""
    paths = sorted(glob.glob("queue/*.json") + glob.glob("queue/done/*.json"),
                   key=lambda p: os.path.basename(p))
    me = os.path.basename(skip_path or "")
    paths = [p for p in paths if os.path.abspath(p) != os.path.abspath(skip_path or "")
             and (not me or os.path.basename(p) < me)]
    out = []
    for p in reversed(paths):
        try:
            out.append(json.load(open(p)))
        except Exception:
            continue
        if len(out) >= n:
            break
    return out


BAIT = re.compile(r"(?i)\b(bet you|you didn't know|you can't (name|guess)|nobody (knows|tells you|has ever)|almost nobody)\b")


def lint(script, recent=()):
    """Return (fails, warns): lists of plain-English problems."""
    fails, warns = [], []
    scenes = script.get("scenes") or []
    if len(scenes) < 5:
        return ["fewer than 5 scenes (the loop chain needs 3-4 loops, a reveal, a tag and a follow line)"], []
    total = sum(len(words(s.get("narration", ""))) for s in scenes)
    if not 60 <= total <= 95:
        fails.append(f"narration is {total} words; the loop chain is {WORDS_MIN}-{WORDS_MAX} words in 26-30 s")
    elif not WORDS_MIN <= total <= WORDS_MAX:
        warns.append(f"narration is {total} words (aim {WORDS_MIN}-{WORDS_MAX})")

    f, w = loop_chain(scenes)
    fails += f
    warns += w

    hook = scenes[0].get("narration", "")
    if len(words(hook)) > 16:
        fails.append(f"hook is {len(words(hook))} words, max 16: \"{hook}\"")
    elif len(words(hook)) > 12:
        warns.append(f"hook is {len(words(hook))} words; something must be off within 2 s: \"{hook}\"")
    if re.match(r"(?i)\s*(hey|hi|welcome|today|in this video|have you ever)", hook):
        fails.append("hook starts with a greeting or slow setup")
    # The old bait format (owner, 2026-12-16 morning) is replaced by the loop chain: a "wait till the
    # end" line is a promise, not a question, and eats 2-3 s of the 26-30.
    for i, s in enumerate(scenes, 1):
        if re.search(r"(?i)wait (till|until) the end", s.get("narration", "")):
            warns.append(f"scene {i} is a 'wait till the end' line; open a real question instead")
    if not scenes[0].get("photo"):
        warns.append("scene 1 has no photo (the hook should open on the most striking picture)")

    ending = _ending(script)
    if not ending:
        fails.append("no reveal line")
    # Owner, 2026-12-15: an announced "Twist:" sounds artificial. Say the reveal plainly.
    for i, s in enumerate(scenes, 1):
        if re.search(r"(?i)\btwist\b|\bbut wait\b", s.get("narration", "")):
            fails.append(f"scene {i} announces a twist; say the fact plainly: \"{s.get('narration', '')}\"")

    for i, s in enumerate(scenes, 1):
        n = s.get("narration", "")
        hits = [x for x in FILLER if x in n.lower()]
        if hits:
            warns.append(f"scene {i} filler/hype words {hits}: \"{n}\"")

    photos = sum(1 for s in scenes if s.get("photo"))
    if photos < len(scenes) - 3:
        warns.append(f"only {photos} of {len(scenes)} scenes have a real photo (aim for all but the follow line)")

    # Anti-repeat: hook and closing frames must differ from the last 3 videos.
    for r in recent:
        rs = r.get("scenes") or []
        if not rs or r.get("title") == script.get("title"):
            continue
        # The bait opener ("I bet you ...") is the owner's format, so compare the whole line, not
        # its first words; the rule is just "don't say the same line 1 as a recent video".
        if (hook.strip().lower() == rs[0].get("narration", "").strip().lower()) if BAIT.search(hook) \
                else _frame(rs[0].get("narration", "")) == _frame(hook):
            fails.append(f"hook opens like a recent video ('{_frame(hook)}...', see \"{r.get('title', '')}\")")
        if ending and _frame(_ending(r)) == _frame(ending):
            fails.append(f"ending opens like a recent video ('{_frame(ending)}...', see \"{r.get('title', '')}\")")
        if r.get("hook_text", "").strip().upper() == script.get("hook_text", "").strip().upper():
            fails.append(f"hook_text is the same as \"{r.get('title', '')}\"")
    return fails, warns


def report(path):
    script = json.load(open(path))
    fails, warns = lint(script, recent_scripts(path))
    print(f"{path}: {'FAIL' if fails else 'OK'}")
    for f in fails:
        print("  FAIL", f)
    for w in warns:
        print("  WARN", w)
    return not fails


if __name__ == "__main__":
    ok = all([report(p) for p in sys.argv[1:]])
    sys.exit(0 if ok else 1)
