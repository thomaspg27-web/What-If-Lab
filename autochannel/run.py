"""One full run: ideas -> script -> voice -> visuals -> edit -> post.

  python -m autochannel.run              # make and post one video
  python -m autochannel.run --no-post    # make a video, don't post (for review)
  python -m autochannel.run --dry-run    # offline test with placeholder assets, no API keys
"""
import argparse
import datetime as dt
import glob
import shutil
import json
import os
import subprocess
import sys

import yaml

from . import assemble


def load(path, default):
    return json.load(open(path)) if os.path.exists(path) else default


def dry_assets(workdir, scenes, v):
    """Placeholder script assets so the edit step can be tested without keys."""
    from PIL import Image, ImageDraw
    colors = [(40, 20, 90), (10, 70, 120), (120, 30, 60), (20, 100, 70), (90, 60, 10), (60, 10, 100), (10, 40, 40)]
    visuals = []
    for i, s in enumerate(scenes):
        if v.get("visual_mode") == "map" and not s.get("card"):
            visuals.append(None)
            continue
        img = Image.new("RGB", (v["width"], v["height"]), colors[i % len(colors)])
        d = ImageDraw.Draw(img)
        for r in range(0, 900, 60):
            d.ellipse([540 - r, 900 - r, 540 + r, 900 + r], outline=(255, 255, 255, 40), width=3)
        p = os.path.join(workdir, f"scene{i:02d}.png")
        img.save(p)
        visuals.append(p)
    words, t = [], 0.3
    for s in scenes:
        for w in s["narration"].split():
            d = 0.12 + 0.045 * len(w)
            words.append((w, t, t + d))
            t += d + 0.05
    narration = os.path.join(workdir, "narration.mp3")
    subprocess.run(["ffmpeg", "-y", "-f", "lavfi", "-i", f"sine=frequency=220:duration={t + 0.5:.2f}",
                    "-af", "volume=0.05", narration], check=True, capture_output=True)
    return visuals, narration, words


DRY_SCRIPT = {
    "topic": "What if the Moon disappeared",
    "title": "What If the Moon Vanished Tonight?",
    "description": "Losing the Moon would change Earth in ways you'd never guess. Visuals and voice are AI-generated.",
    "hashtags": ["shorts", "science", "whatif", "space", "moon"],
    "headline": "What if the *Moon* vanished tonight?",
    "hook_text": "NO MORE MOON?",
    "scenes": [
        {"narration": "Tonight, the Moon vanishes. And that's the least scary part.", "visual": ""},
        {"narration": "First, the tides shrink to a third of their size. Coastlines go quiet.", "visual": "", "keywords": ["tides", "third"]},
        {"narration": "Nights get darker than humans have ever known.", "visual": ""},
        {"narration": "Over thousands of years, Earth's tilt starts to wobble wildly.", "visual": ""},
        {"narration": "Seasons could swing from scorching to frozen.", "visual": ""},
        {"narration": "But the strangest part? Our days would stop getting longer.", "visual": ""},
        {"narration": "The Moon has been slowing us down for billions of years. Follow for more.", "visual": ""},
    ],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--script", help="with --dry-run: use this script file instead of the sample")
    ap.add_argument("--no-post", action="store_true")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(args.config))
    v, pub = cfg["video"], cfg["publish"]
    history = load("history.json", [])
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M%S")
    workdir = os.path.join("out", stamp)
    os.makedirs(workdir, exist_ok=True)

    if not (args.dry_run or args.no_post) and cfg.get("mode", "paid") != "free":
        missing = [k for k in ("XAI_API_KEY", "UPLOADPOST_API_KEY", "UPLOADPOST_USER") if not os.environ.get(k)]
        if missing:
            print("Setup not finished, skipping this run. Missing secrets: " + ", ".join(missing))
            return
    queued = None
    script = None
    from . import telegram
    control = telegram.process_commands(history) if not args.dry_run else {}
    if control.get("paused") and not args.no_post:
        print("Paused from Telegram; skipping this run.")
        return
    if args.dry_run:
        script = json.load(open(args.script)) if args.script else DRY_SCRIPT
        visuals, narration, words = dry_assets(workdir, script["scenes"], v)
    elif cfg.get("mode", "paid") == "free":
        from . import free
        queue = sorted(glob.glob("queue/*.json"))
        if not queue:
            print("Script queue is empty; nothing to post. Add scripts to queue/.")
            return
        queued = queue[0]
        script = json.load(open(queued))
        print(f"1/3 Script from queue: {script['title']}")
        print("2/3 Free voice")
        narration = os.path.join(workdir, "narration.mp3")
        full = " ".join(s["narration"].strip() for s in script["scenes"])
        fv = cfg.get("free", {})
        words = free.tts(full, narration, fv.get("voice", "en-US-AndrewMultilingualNeural"),
                         fv.get("rate", "+8%"))
        print("3/3 Stock footage")
        used, visuals = set(), []
        for i, s in enumerate(script["scenes"]):
            p = os.path.join(workdir, f"scene{i:02d}.mp4")
            visuals.append(free.stock_clip(s.get("stock_query") or s["visual"], p, used))
    else:
        from . import checker, grok, scout, writer
        queue = sorted(glob.glob("queue/*.json"))
        if queue and not control.get("topics"):
            # Scripts written and checked by Claude on the owner's plan (daily scheduled task).
            queued = queue[0]
            script = json.load(open(queued))
            print(f"1-3/6 Script from queue (already checked): {script['title']}")
        else:
            script = None
    if not args.dry_run and cfg.get("mode", "paid") != "free" and script is None:
        print("1/6 Trend Scout (Grok + live X search)")
        ideas = scout.scout(cfg, history, control.get("topics", []))
        if control.get("topics"):
            ideas = ("OWNER REQUEST, use this topic: " + control["topics"][0] + "\n\n" + ideas)
        print("2/6 Writer (Claude)")
        script = writer.write_script(cfg, ideas, history)
        print(f"    -> {script['title']}")
        if not os.environ.get("ANTHROPIC_API_KEY"):
            print("    (no Claude API key: Grok wrote and checks this script)")
        print("3/6 Checker (Claude)")
        verdict = checker.check(cfg, script)
        if not verdict["approved"]:
            print("    rejected, writing a different one:", verdict["issues"])
            script = writer.write_script(cfg, ideas + "\n\nDo NOT use: " + script["topic"], history)
            verdict = checker.check(cfg, script)
            if not verdict["approved"]:
                telegram.send("Checker blocked today's video: " + "; ".join(verdict["issues"]))
                raise SystemExit(1)
        script = verdict["script"]
        if verdict["issues"]:
            print("    fixed:", "; ".join(verdict["issues"]))
        if control.get("topics"):
            control["topics"].pop(0)
            telegram.save_state(control)

    if not args.dry_run and cfg.get("mode", "paid") != "free":
        print("4/6 Voice (Grok)")
        narration = os.path.join(workdir, "narration.mp3")
        full = " ".join(s["narration"].strip() for s in script["scenes"])
        try:
            if v.get("tts") == "elevenlabs" and os.environ.get("ELEVENLABS_API_KEY"):
                from . import eleven
                words = eleven.tts(full, narration, v["elevenlabs_voice_id"],
                                   v.get("elevenlabs_model", "eleven_multilingual_v2"), v.get("speech_speed", 1.0))
            else:
                words = grok.tts(full, narration, v["voice_id"], v.get("speech_speed", 1.0))
        except Exception as e:
            print(f"    voice failed ({e}), using Grok {v['voice_id']}")
            try:
                words = grok.tts(full, narration, v["voice_id"], v.get("speech_speed", 1.0))
            except Exception as e2:
                print(f"    Grok {v['voice_id']} failed ({e2}), using rex")
                words = grok.tts(full, narration, "rex", v.get("speech_speed", 1.0))

        print("5/6 Visuals (Grok Imagine)")
        visuals = []
        if v.get("visual_mode") == "map":
            for i, s in enumerate(script["scenes"]):
                p = None
                if s.get("card"):
                    p = os.path.join(workdir, f"card{i:02d}.png")
                    try:
                        grok.image(cfg["models"]["image"], f"{s['card']}. {v.get('card_style', '')}", p,
                                   aspect_ratio="4:3")
                    except Exception as e:  # the map still works without the picture
                        print(f"    card {i + 1} skipped: {e}")
                        p = None
                visuals.append(p)
            script["style"] = "map"

        m = cfg.get("mascot", {})
        if v.get("visual_mode") == "map":
            m = {}
        style = "mascot" if m.get("enabled") else "plain"
        if m.get("enabled") and m.get("ab_test"):
            style = "mascot" if len(history) % 2 == 0 else "plain"
        print(f"    style: {style}")
        ref = m.get("reference", "assets/mascot.png")
        if style == "mascot" and not os.path.exists(ref):
            grok.image(cfg["models"]["image"], f"Character design sheet, single full-body front view of "
                       f"{m['description']}, plain light background. {v['image_style']}", ref, aspect_ratio="1:1")
        for i, s in enumerate(script["scenes"] if v.get("visual_mode") != "map" else []):
            p = os.path.join(workdir, f"scene{i:02d}.png")
            if style == "mascot":
                try:
                    grok.image_edit(cfg["models"]["image"],
                                    f"Keep this exact character (same body, markings, proportions) as the main character "
                                    f"of this scene, doing what it describes: {s['visual']}. Vertical 9:16. {v['image_style']}",
                                    ref, p)
                    visuals.append(p)
                    continue
                except Exception as e:
                    print(f"    mascot scene failed, plain image instead: {e}")
            grok.image(cfg["models"]["image"], f"{s['visual']}. {v['image_style']}", p)
            visuals.append(p)
        if v.get("visual_mode") != "map":
            script["style"] = style
        n_anim = int(v.get("animated_scenes", 1 if v.get("hook_clip") else 0))
        if v.get("visual_mode") == "map":
            n_anim = 0
        n = len(visuals)
        picks = [0, n // 2, n - 2, 1, n - 1, 2, 3, 4, 5, 6][:max(0, min(n_anim, n))]
        try:  # make each clip as long as its scene so nothing loops
            spans = assemble.scene_spans(script["scenes"], words, assemble.probe_duration(narration))
        except Exception:
            spans = []
        for i in dict.fromkeys(p for p in picks if 0 <= p < n):
            try:
                clip = os.path.join(workdir, f"anim{i:02d}.mp4")
                secs = v.get("clip_seconds", 6)
                if i < len(spans):
                    secs = max(3, min(10, int(spans[i][1] - spans[i][0] + 0.99)))
                grok.video(cfg["models"]["video"],
                           f"{script['scenes'][i]['visual']}. The main character is Dummy, the low-poly "
                           "crash-test dummy in the image: he clearly moves and acts this out with lively, "
                           "exaggerated cartoon character animation and comic timing. Keep his exact look "
                           "and the flat-shaded low-poly 3D style. Mostly steady camera. No text, no speech.",
                           clip, image_path=visuals[i], duration=secs,
                           resolution=v.get("clip_resolution", "720p"))
                visuals[i] = clip
            except Exception as e:  # a still image with zoom is a fine fallback
                print(f"    animation for scene {i + 1} skipped: {e}")

    print("6/6 Editing video")
    with open(os.path.join(workdir, "script.json"), "w") as f:
        json.dump(script, f, indent=2)
    final = os.path.join(workdir, "final.mp4")
    headline = script.get("headline") or script["title"]
    assemble.build(workdir, script["scenes"], visuals, narration, words, final, v["width"], v["height"],
                   headline=headline, brand=cfg["channel"].get("name", ""),
                   text_style=v.get("text_style", "breaking"), hook_text=script.get("hook_text", ""),
                   visual_mode=v.get("visual_mode", "images"))
    print(f"Video ready: {final}")

    links = []
    if not (args.dry_run or args.no_post):
        from . import publish
        platforms = [p for p in ("youtube", "tiktok", "instagram") if pub.get(p)]
        try:
            if pub.get("service", "uploadpost") == "uploadpost":
                res = publish.uploadpost(final, script, platforms, pub.get("ai_disclosure", True),
                                         pub.get("youtube_privacy", "public"),
                                         pub.get("tiktok_privacy", "PUBLIC_TO_EVERYONE"))
                links.append(f"posted to {', '.join(platforms)}: {res.get('request_id') or res.get('post_id') or 'ok'}")
            else:
                tags = [t.lstrip("#") for t in script["hashtags"]]
                if pub.get("youtube"):
                    links.append(publish.youtube_upload(final, script["title"], script["description"], tags,
                                 pub.get("youtube_privacy", "public"), pub.get("ai_disclosure", True)))
                if pub.get("tiktok"):
                    caption = f"{script['title']} " + " ".join(f"#{t}" for t in tags)
                    links.append(publish.tiktok_upload(final, caption, pub.get("tiktok_privacy", "PUBLIC_TO_EVERYONE"),
                                 pub.get("ai_disclosure", True)))
            telegram.send_video(final, f"Posted: {script['title']}")
        except Exception as e:
            print(f"Posting failed: {e}", file=sys.stderr)
            telegram.send(f"Posting failed for '{script['title']}': {e}")
            raise
        print("\n".join(links))

    if queued and not args.no_post:
        os.makedirs("queue/done", exist_ok=True)
        shutil.move(queued, os.path.join("queue/done", os.path.basename(queued)))
    if not args.dry_run:
        history.append({"date": stamp, "topic": script["topic"], "title": script["title"],
                        "style": script.get("style", ""), "links": links})
        json.dump(history, open("history.json", "w"), indent=2)


if __name__ == "__main__":
    main()
