"""Quick checks on a script JSON before it goes in the queue (no API calls, free).

    python -m autochannel.script_lint queue/016-something.json [more.json ...]

Exits 1 if a script has a hard problem (FAIL). WARN lines are worth fixing but don't block.
Rules adapted from fahniazz/claude-shorts-skills (MIT): no filler, hook first, a natural ending,
and never reuse the hook or closing frame of the last 3 videos.
"""
import glob
import json
import os
import re
import sys

SIGN_OFF = "If you want to learn more about the world, hit the follow button."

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
    last = script["scenes"][-1]["narration"].replace(SIGN_OFF, "").strip()
    return last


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


BAIT = re.compile(r"(?i)\b(bet you|you didn't know|you can't (name|guess)|nobody (knows|tells you|has ever)|almost nobody)\b"
                  r"|^\s*(\d+|three|four|five|seven|ten) (places|things|countries|cities|reasons|ways|animals|facts)\b"  # numbered claim
                  r"|\b(only|never|nobody|biggest|largest|deepest|tallest|oldest|no one|isn't|can't|doesn't|record|ever)\b")  # bold claim


def lint(script, recent=()):
    """Return (fails, warns): lists of plain-English problems."""
    fails, warns = [], []
    scenes = script.get("scenes") or []
    if len(scenes) < 3:
        return ["fewer than 3 scenes"], []
    total = sum(len(words(s.get("narration", ""))) for s in scenes)
    if not 130 <= total <= 195:
        warns.append(f"narration is {total} words (aim 140-185)")

    hook = scenes[0].get("narration", "")
    if len(words(hook)) > 16:
        fails.append(f"hook is {len(words(hook))} words, max 16: \"{hook}\"")
    # Owner, 2026-12-16: line 1 is a bait line to the viewer ("I bet you a million dollars you didn't
    # know this about the world."), and an early "Wait till the end to see ..." line keeps them watching.
    if not BAIT.search(hook):
        warns.append("line 1 isn't a bait line, bold claim or numbered claim (see SCRIPT_GUIDE Bait hooks)")
    if not any(re.search(r"(?i)wait (till|until) the end", s.get("narration", "")) for s in scenes[1:4]):
        fails.append("no 'Wait till the end to see ...' line in scenes 2-4 (owner rule)")
    if re.match(r"(?i)\s*(hey|hi|welcome|today|in this video|have you ever)", hook):
        fails.append("hook starts with a greeting or slow setup")
    if not scenes[0].get("photo"):
        warns.append("scene 1 has no photo (the hook should open on the most striking picture)")

    last = scenes[-1].get("narration", "")
    if SIGN_OFF not in last:
        fails.append("last scene does not end with the follow line")
    ending = _ending(script)
    if not ending:
        fails.append("last scene has no closing line before the follow line")
    # Owner, 2026-12-15: an announced "Twist:" sounds artificial. End naturally.
    for i, s in enumerate(scenes, 1):
        if re.search(r"(?i)\btwist\b|\bbut wait\b", s.get("narration", "")):
            fails.append(f"scene {i} announces a twist; say the fact plainly: \"{s.get('narration', '')}\"")

    # No filler: every scene should carry a number, a place or a named thing.
    for i, s in enumerate(scenes, 1):
        n = s.get("narration", "")
        low = n.lower()
        hits = [f for f in FILLER if f in low]
        if hits:
            warns.append(f"scene {i} filler/hype words {hits}: \"{n}\"")
        if i not in (1, len(scenes)) and not n.strip().endswith("?"):
            has_number = bool(re.search(r"\d|\b(one|two|three|four|five|six|seven|eight|nine|ten|hundred|thousand|million|billion|trillion|half|twice|double|triple)\b", low))
            has_name = bool(re.search(r"(?<!^)(?<![.!?] )\b[A-Z][a-z]+", n.strip()))
            if not has_number and not has_name and not re.search(r"(?i)wait (till|until) the end|\bbet you\b", n):
                warns.append(f"scene {i} has no number or named place/thing (filler?): \"{n}\"")
        if n.count(".") + n.count("?") + n.count("!") > 2 and i != len(scenes):
            warns.append(f"scene {i} is more than one sentence")

    # Bait hooks (owner, 2026-12-15): a re-hook in the middle, where people swipe.
    REHOOK = r"\?\s*$|^(but|so why|so what|yet|still,)\b|not even|strangest|real reason|gets (worse|stranger|bigger)|that's not all"
    if len(scenes) >= 11 and not any(re.search(REHOOK, s.get("narration", "").strip(), re.I) for s in scenes[5:11]):
        warns.append("no re-hook in scenes 6-11 (a new question or a stakes-raising 'but' keeps people from swiping)")

    photos = sum(1 for s in scenes if s.get("photo"))
    if photos < 10 and len(scenes) >= 13:
        warns.append(f"only {photos} scenes have a real photo (aim 10+)")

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
