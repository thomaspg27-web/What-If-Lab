"""Checker bot: Claude reviews every script before anything is made or posted.

It checks facts and platform rules, then scores the script on a fixed rubric (adapted from
fahniazz/claude-shorts-skills, MIT). A script must reach 8.0 overall, 8 on Substance and at least
6 everywhere else. If it doesn't, the checker applies its own fixes and scores again (2 rounds max).
"""
import json
import os

import anthropic

from . import script_lint
from .writer import SCRIPT_SCHEMA

# criterion -> (weight, what a 10 looks like)
RUBRIC = {
    "hook": (2.0, "loop 1 opens in line 1 and something is off within 2 s; no greeting, setup, 'I bet you' "
                  "filler or 'wait till the end' line; shows the mystery without answering it"),
    "substance": (2.0, "every close is one real, checkable fact (a number, a place, a cause); no filler, "
                       "no repeats, no size word without its number ('huge', 'tons of'), no hype without a fact, "
                       "nothing everybody already knows"),
    "curiosity": (1.5, "THE LOOP CHAIN: 3-4 loops, each bigger or weirder; each loop closes 3-8 s after it opens and "
                       "the close opens the next one in the same breath; no 3-second stretch without an open question; "
                       "one time jump ('40 minutes later', '11 times'); 70-80 words, run-on sentences, no slow fragments"),
    "ending": (1.5, "the reveal reframes the whole video and is said plainly (never announced as a 'twist'); "
                    "a tag line right after it; the last line is 'Follow or ...' tied to the joke"),
    "picturable": (1.0, "every scene has one clear map move or real photo of exactly what it names"),
    "voice": (1.0, "sounds spoken: fast, clear and curious, short words, no AI tells ('delve', 'game-changer', "
                   "lists of three, 'buckle up')"),
    "originality": (1.0, "our own angle; hook and reveal are not the same frame as recent videos"),
}
GATE_TOTAL, GATE_SUBSTANCE, GATE_FLOOR = 8.0, 8, 6

VERDICT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["approved", "issues", "scores", "script"],
    "properties": {
        "approved": {"type": "boolean"},
        "issues": {"type": "array", "items": {"type": "string"}},
        "scores": {"type": "object", "additionalProperties": False, "required": list(RUBRIC),
                   "properties": {k: {"type": "integer"} for k in RUBRIC}},
        "script": SCRIPT_SCHEMA,
    },
}


def total(scores):
    w = sum(v[0] for v in RUBRIC.values())
    return round(sum(scores.get(k, 0) * v[0] for k, v in RUBRIC.items()) / w, 2)


def passes(scores):
    return (total(scores) >= GATE_TOTAL and scores.get("substance", 0) >= GATE_SUBSTANCE
            and min(scores.get(k, 0) for k in RUBRIC) >= GATE_FLOOR)


def _prompt(cfg, script, lint_notes, recent):
    rubric = "\n".join(f"- {k} (x{w}): 10 = {desc}" for k, (w, desc) in RUBRIC.items())
    recent_lines = "\n".join(f"- hook: \"{r['scenes'][0]['narration']}\" | ending: \"{script_lint._ending(r)}\""
                             for r in recent if r.get("scenes")) or "- none"
    lessons = ""
    if os.path.exists("state/lessons.md"):
        lessons = "\nWhat our own published videos taught us (follow it):\n" + open("state/lessons.md").read()[:3000]
    from . import reels
    if reels.playbook_prompt():
        lessons += "\n" + reels.playbook_prompt()
    from .writer import LOOP_CHAIN
    return f"""You are the quality and safety checker for a faceless "teach people about the world" Shorts channel.
Review this script JSON strictly.

1. Facts: is every claim accurate? Fix wrong numbers or overstatements, or hedge them ("scientists think").
2. Rules: nothing that breaks YouTube, TikTok or Instagram policies, no medical or financial advice,
   no real living people, no gore or fear-mongering, no misleading clickbait the video doesn't pay off.
3. Visual prompts must not ask for text, logos, or real people.
{LOOP_CHAIN}
4. Score the ORIGINAL script 0-10 on each line of this rubric:
{rubric}
   Pass = weighted total >= {GATE_TOTAL}, substance >= {GATE_SUBSTANCE}, nothing below {GATE_FLOOR}.
5. Then improve it: apply the 3 most valuable fixes (rewrite lines as open -> close pairs, close any
   3-second stretch with no open question, cut filler, sharpen the hook, make the reveal reframe the video;
   remove any "Twist:" label). Keep the same topic and JSON structure, keep each scene's "loop" beat
   accurate, keep 70-80 words, and keep the reveal -> tag line -> "Follow or ..." ending.

The automatic linter found: {json.dumps(lint_notes) if lint_notes else "nothing"}
Recent videos (the hook and the ending must NOT open the same way as these):
{recent_lines}
{lessons}
Return the improved script in "script", the scores of the ORIGINAL in "scores", every problem and fix
in "issues", and set approved=false only if the topic itself can't be made accurate and safe.

Script:
{json.dumps(script, indent=2)}
"""


def _ask(cfg, prompt):
    if not os.environ.get("ANTHROPIC_API_KEY"):
        from . import writer
        return writer._grok_json_verdict(cfg, prompt, VERDICT_SCHEMA)
    client = anthropic.Anthropic()
    resp = client.beta.messages.create(
        model=cfg["models"]["script"],
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "high",
                       "format": {"type": "json_schema", "schema": VERDICT_SCHEMA}},
        messages=[{"role": "user", "content": prompt}],
    )
    if resp.stop_reason == "refusal":
        return {"approved": False, "issues": ["Checker declined to review this topic"], "scores": {}, "script": None}
    return json.loads("".join(b.text for b in resp.content if b.type == "text"))


def check(cfg, script, rounds=2):
    """Fact/safety check + scored quality gate.

    Returns {approved, passed_gate, issues, scores, total, script}. approved=False only for facts/safety."""
    recent = script_lint.recent_scripts()
    issues = []
    for n in range(rounds + 1):
        fails, warns = script_lint.lint(script, recent)
        v = _ask(cfg, _prompt(cfg, script, fails + warns, recent))
        issues += v.get("issues", [])
        if not v.get("approved", False) or not v.get("script"):
            return {"approved": False, "issues": issues, "scores": v.get("scores", {}), "total": 0,
                    "script": script}
        scores = v.get("scores", {})
        # The scores are for the script we sent; if it already passes (and the linter has no hard
        # fails), keep the checker's polished version and stop.
        if passes(scores) and not fails:
            return {"approved": True, "passed_gate": True, "issues": issues, "scores": scores,
                    "total": total(scores), "script": v["script"]}
        issues.append(f"quality round {n + 1}: {total(scores)}/10 {scores}, below the gate; applying fixes")
        script = v["script"]
    # Facts and safety passed, so the slot still gets a video (the owner wants no missed posts), but
    # the run log and Telegram say it is below the bar.
    issues.append(f"still below the {GATE_TOTAL}/10 quality gate after {rounds} rounds of fixes; posting the best version")
    return {"approved": True, "passed_gate": False, "issues": issues, "scores": scores, "total": total(scores),
            "script": script}
