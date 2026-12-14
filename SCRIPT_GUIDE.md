# Script guide (daily script task)

Write new scripts into `queue/` as JSON files named `NNN-short-slug.json` (continue the numbering).
Check `history.json`, `queue/` and `queue/done/` so no topic repeats.

## The brand: Dummy tests it so you don't have to
- Recurring character: **Dummy**, a low-poly crash-test dummy. He volunteers for every What If.
- Narrator: calm, deadpan lab voice. Clean comedy, no swearing.
- Topics: about 2 in 3 are everyday and personal ("What if you never slept?", "only ate pizza?",
  "never stopped sneezing?"). The rest are big science (Moon vanishes, Earth stops spinning),
  still told through Dummy.
- Length: ~100 words, 35-45 seconds.

## Script shape (7 scenes)
1. Hook: the question to the viewer, then "Dummy volunteered."
   e.g. "What happens if you never sleep again? Dummy volunteered."
2-5. A time or step ladder ("Hour 24.", "Day 3.", "Step 2."). Each rung = one true fact + what
   visibly happens to Dummy, more absurd every time.
6. Twist: a real fact nobody expects.
7. Callback to the opening, then exactly: "Experiment over. Dummy's fine. Probably."

## JSON format
{"topic": "...", "title": "What happens if you ...? (< 70 chars)",
 "description": "2 sentences. Voice and video are AI-assisted.",
 "hashtags": ["shorts", "whatif", ...5-8 total],
 "hook_text": "2-4 punchy words shown huge in yellow for the first seconds, e.g. NO SLEEP. EVER.",
 "headline": "under 40 chars, 1-2 words in *stars*, e.g. What if you *never slept*?",
 "scenes": [7 x {"narration": "...", "visual": "...", "stock_query": "2-3 word Pexels search",
                 "keywords": ["1-2 exact words from narration to flash orange"]}]}

## Rules
- visual: what Dummy is doing and where, one clear action, simple everyday set. Call him "Dummy";
  his look and the low-poly cartoon style are added automatically. No text in images.
- Facts must be accurate; hedge with "scientists think" when uncertain.
- Comic harm only (Dummy flops, wobbles, falls apart at the bolts); no gore, no real living people,
  no medical or financial advice.
- stock_query: generic footage that exists on Pexels (fallback only).
