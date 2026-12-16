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
    "hook": (2.0, "scene 1 is a bait line ('I bet you didn't know...'), a bold claim paid off at the end, or a numbered claim ('3 places...') with a credibility line naming the source; scene 2 a tease that doesn't give it away, "
                  "scene 3 a 'wait till the end to see...' line the ending pays off; grabs in under 3 s, "
                  "no greeting or setup, shows the mystery without answering it"),
    "substance": (2.0, "every scene teaches one real, checkable fact (a number, a place, a cause); no filler, "
                       "no repeats, no size word without its number ('huge', 'tons of'), no hype without a fact, "
                       "nothing everybody already knows"),
    "curiosity": (1.5, "bait hooks: scenes 1-3 tease the main thing without giving it away, the middle builds "
                       "anticipation, and the reveal lands in the last 1-2 scenes; the hook opens a loop only the ending closes; scene 3 says "
                       "wait till the end to see ...; one re-hook (new question or a stakes-raising 'but') in "
                       "scenes 6-11; every promise is paid off; no hype or announced twist; "
                       "each answer opens the next question ('so why...?', 'but...'); a number is explained a "
                       "line later; the viewer always has a reason to stay for the next scene"),
    "ending": (1.5, "ends naturally on the most interesting fact the story was building to, said plainly "
                    "(never announced as a 'twist' or bolted on), and the payoff ties back to the hook"),
    "picturable": (1.0, "every scene has one clear map move or real photo of exactly what it names"),
    "voice": (1.0, "sounds spoken: short words, clear and curious, no AI tells ('delve', 'game-changer', "
                   "lists of three, 'buckle up')"),
    "originality": (1.0, "our own angle; hook and closing line are not the same frame as recent videos"),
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
    return f"""You are the quality and safety checker for a faceless "teach people about the world" Shorts channel.
Review this script JSON strictly.

1. Facts: is every claim accurate? Fix wrong numbers or overstatements, or hedge them ("scientists think").
2. Rules: nothing that breaks YouTube, TikTok or Instagram policies, no medical or financial advice,
   no real living people, no gore or fear-mongering, no misleading clickbait the video doesn't pay off.
3. Visual prompts must not ask for text, logos, or real people.
4. Score the ORIGINAL script 0-10 on each line of this rubric:
{rubric}
   Pass = weighted total >= {GATE_TOTAL}, substance >= {GATE_SUBSTANCE}, nothing below {GATE_FLOOR}.
5. Then improve it: apply the 3 most valuable fixes (rewrite lines, cut filler, sharpen the hook,
   make the ending flow from the story; remove any "Twist:" label). Keep the same topic, scene count and JSON structure, and keep the last line
   "{cfg['channel'].get('sign_off', '')}" exactly.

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
