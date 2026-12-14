"""Checker bot: Claude reviews every script before anything is made or posted.

It checks facts, platform rules and hook strength, and returns a corrected script
or blocks the post.
"""
import json
import os

import anthropic

from .writer import SCRIPT_SCHEMA

VERDICT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["approved", "issues", "script"],
    "properties": {
        "approved": {"type": "boolean"},
        "issues": {"type": "array", "items": {"type": "string"}},
        "script": SCRIPT_SCHEMA,
    },
}


def check(cfg, script):
    prompt = f"""You are the quality and safety checker for a faceless science Shorts channel.
Review this script JSON strictly:

1. Facts: is every claim scientifically accurate? Fix wrong numbers or overstatements,
   or hedge them ("scientists think").
2. Rules: nothing that breaks YouTube, TikTok or Instagram policies, no medical or financial advice,
   no real living people, no gore or fear-mongering, no misleading clickbait the video doesn't pay off.
   Conspiracy topics (topic_type "conspiracy") must be framed as a hypothetical "What if it
   were true?", must say what the evidence actually shows, and must never endorse the theory.
   Reject any conspiracy about health, vaccines, elections, real people or recent tragedies.
3. Hook: scene 1 must grab attention in under 2 seconds. Tighten it if weak.
4. Visual prompts must not ask for text, logos, or real people.

Return the corrected script in "script" (same structure, keep what is good), list the
problems you found in "issues", and set approved=false only if the topic itself can't be
made accurate and safe.

Script:
{json.dumps(script, indent=2)}
"""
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
        return {"approved": False, "issues": ["Checker declined to review this topic"], "script": script}
    return json.loads("".join(b.text for b in resp.content if b.type == "text"))
