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
        if v.get("visual_mode") == "map" and not (s.get("card") or s.get("photo")):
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


def _voice(cfg, script, workdir):
    v = cfg["video"]
    from . import grok
    narration = os.path.join(workdir, "narration.mp3")
    full = " ".join(s["narration"].strip() for s in script["scenes"])
    try:
        if v.get("tts") == "elevenlabs" and os.environ.get("ELEVENLABS_API_KEY"):
            from . import eleven
            words = eleven.tts(full, narration, v["elevenlabs_voice_id"],
                               v.get("elevenlabs_model", "eleven_multilingual_v2"),
                               v.get("elevenlabs_speed", 1.0))
        else:
            words = grok.tts(full, narration, v["voice_id"], v.get("speech_speed", 1.0))
    except Exception as e:
        print(f"    voice failed ({e}), using Grok {v['voice_id']}")
        try:
            words = grok.tts(full, narration, v["voice_id"], v.get("speech_speed", 1.0))
        except Exception as e2:
            print(f"    Grok {v['voice_id']} failed ({e2}), using rex")
            words = grok.tts(full, narration, "rex", v.get("speech_speed", 1.0))
    narration, words = _trim_lead(narration, words)
    return _tempo(narration, words, float(v.get("voice_tempo", 1.0)))


def _tempo(narration, words, tempo):
    """Speed the finished voice up without changing its pitch (ffmpeg atempo)."""
    if abs(tempo - 1.0) < 0.01:
        return narration, words
    tmp = narration + ".tempo.mp3"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", narration, "-filter:a", f"atempo={tempo:.3f}",
                    "-c:a", "libmp3lame", "-q:a", "2", tmp], check=True)
    os.replace(tmp, narration)
    return narration, [(w, a / tempo, b / tempo) for w, a, b in words]


def _trim_lead(narration, words, keep=0.05):
    """Voice starts on the very first frame: cut any silence before the first word."""
    if not words or words[0][1] <= keep + 0.05:
        return narration, words
    cut = words[0][1] - keep
    tmp = narration + ".trim.mp3"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{cut:.3f}", "-i", narration,
                    "-c:a", "libmp3lame", "-q:a", "2", tmp], check=True)
    os.replace(tmp, narration)
    print(f"    trimmed {cut:.2f} s of silence before the first word")
    return narration, [(w, max(0.0, a - cut), max(0.0, b - cut)) for w, a, b in words]


def _visuals(cfg, script, workdir, history, narration, words):
    v = cfg["video"]
    from . import grok
    visuals = []
    if v.get("visual_mode") == "map":
        real = v.get("photos", "real") == "real"
        used, found = set(), []
        for i, s in enumerate(script["scenes"]):
            p = None
            query = s.get("photo") or ""
            if query or s.get("card"):
                p = os.path.join(workdir, f"card{i:02d}.jpg")
                try:
                    if real:
                        from . import photos
                        hit = photos.find(cfg, query or s["card"], p, subject=query or s["card"],
                                          ai_prompt=s.get("card") or query, aspect="4:3", used=used)
                        found.append(hit)
                    else:
                        grok.image(cfg["models"]["image"], f"{s.get('card') or query}. {v.get('card_style', '')}", p,
                                   aspect_ratio="4:3")
                except Exception as e:  # the map still works without the picture
                    print(f"    card {i + 1} skipped: {e}")
                    p = None
            visuals.append(p)
        credit = photos.credits_line(found) if real else ""
        if credit:
            script["photo_credits"] = credit
        script["style"] = "map"
        return visuals

    m = cfg.get("mascot", {})
    style = "mascot" if m.get("enabled") else "plain"
    if m.get("enabled") and m.get("ab_test"):
        style = "mascot" if len(history) % 2 == 0 else "plain"
    ref = m.get("reference", "assets/mascot.png")
    if style == "mascot" and not os.path.exists(ref):
        grok.image(cfg["models"]["image"], f"Character design sheet, single full-body front view of "
                   f"{m['description']}, plain light background. {v['image_style']}", ref, aspect_ratio="1:1")
    for i, s in enumerate(script["scenes"]):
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
    script["style"] = style
    n_anim = int(v.get("animated_scenes", 1 if v.get("hook_clip") else 0))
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
                       f"{script['scenes'][i]['visual']}. Lively animation, mostly steady camera. No text, no speech.",
                       clip, image_path=visuals[i], duration=secs, resolution=v.get("clip_resolution", "720p"))
            visuals[i] = clip
        except Exception as e:  # a still image with zoom is a fine fallback
            print(f"    animation for scene {i + 1} skipped: {e}")
    return visuals


SURPRISE_LINE = "Wait till the end for the big surprise."
WORLD_LINE = "Did you know this about our world?"


def apply_variant(cfg, script, variant):
    """A/B test (owner, 2026-12-15): one video a day promises a big surprise up front and asks
    "Did you know this about our world?" at the end. The surprise is the script's closing fact,
    a real fact about the topic, so the promise is always paid off."""
    script = json.loads(json.dumps(script))
    if variant != "surprise" or len(script.get("scenes", [])) < 4:
        script["hook_variant"] = "standard"
        return script
    sc = script["scenes"]
    first = sc[0]
    sc.insert(1, {"narration": SURPRISE_LINE, "visual": first.get("visual", ""),
                  "map": first.get("map"), "label": "BIG SURPRISE AT THE END",
                  "card": "", "photo": "", "keywords": ["big surprise"]})
    last = sc[-1]
    sign = cfg["channel"].get("sign_off", "")
    text = last["narration"].strip()
    if sign and text.endswith(sign):
        text = text[: -len(sign)].rstrip()
    i = len(sc) - 1  # the surprise reveal is the last scene's closing fact; label it
    last["narration"] = f"{text} {WORLD_LINE}" + (f" {sign}" if sign else "")
    last["label"] = "THE SURPRISE"
    script["hook_variant"] = "surprise"
    return script


def estimate_cost(cfg, script):
    """Rough dollars per video, so Management can keep the budget honest."""
    v = cfg["video"]
    n = len(script.get("scenes", []))
    cost = 0.02  # trends + checker share
    cost += 0.05 if v.get("tts") == "elevenlabs" else 0.02
    if v.get("visual_mode") == "map":
        cost += 0.02 * sum(1 for s in script.get("scenes", []) if s.get("card") or s.get("photo"))
    else:
        cost += 0.02 * n + 0.03 * 6 * int(v.get("animated_scenes", 0))
    return round(cost, 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--script", help="with --dry-run: use this script file instead of the sample")
    ap.add_argument("--no-post", action="store_true")
    ap.add_argument("--script-file", default=os.environ.get("SCRIPT_FILE", ""), help="make this exact script (already checked), e.g. one the owner picked")
    ap.add_argument("--variant", default=os.environ.get("VARIANT") or "standard", choices=["standard", "surprise"],
                    help="A/B test: surprise = 'wait till the end for the big surprise' version")
    ap.add_argument("--lane", default=os.environ.get("LANE") or "main",
                    help="which lane in config.yaml (main = YouTube+TikTok, instagram = Instagram-only videos)")
    args = ap.parse_args()

    from .team import Team, health_check
    cfg = yaml.safe_load(open(args.config))
    v, pub, tm = cfg["video"], cfg["publish"], cfg.get("team", {})
    lane = (cfg.get("lanes") or {}).get(args.lane) or {}
    if args.lane != "main" and not lane:
        raise SystemExit(f"Unknown lane '{args.lane}' (add it under lanes: in config.yaml)")
    qdir = lane.get("queue", "queue")
    if lane.get("topic_hint"):  # fresh scripts for this lane lean on its topics
        cfg["channel"] = dict(cfg["channel"], niche=lane["topic_hint"].strip() + " " + cfg["channel"]["niche"])
    history = load("history.json", [])
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M%S")
    workdir = os.path.join("out", stamp + ("" if args.lane == "main" else f"-{args.lane}"))
    os.makedirs(workdir, exist_ok=True)
    mode = "dry run" if args.dry_run else ("test (no posting)" if args.no_post else "live")
    team = Team(stamp, mode)
    paid = cfg.get("mode", "paid") != "free"

    # ---- CEO opens the run; Operations checks everyone can work ----------
    team.say("ceo", f"Opening run {stamp} ({mode}, {args.lane} lane). Operations, is everyone ready?", to="ops")
    with team.work("ops", "health", "Checking keys, tools and recent runs"):
        issues, qsize = health_check(team, cfg, history, args)
    if issues:
        team.say("ops", "Not ready: " + "; ".join(issues), to="ceo", kind="alert")
        if any(i.startswith("missing secrets") for i in issues) and not (args.dry_run or args.no_post):
            team.say("ceo", "Setup not finished, so no video this slot. Standing down.")
            team.finish("skipped", "setup not finished")
            return
    else:
        team.say("ops", f"All systems green. {qsize} scripts in the queue.", to="ceo")

    # ---- Management: owner commands, queue, plan ---------------------------
    queued = None
    script = None
    from . import telegram
    with team.work("mgmt", "plan", "Reading owner commands and the queue"):
        control = telegram.process_commands(history) if not args.dry_run else {}
        queue = sorted(glob.glob(os.path.join(qdir, "*.json")))
    if control.get("paused") and not args.no_post:
        team.say("mgmt", "Owner paused the channel from Telegram.", to="ceo", kind="alert")
        team.say("ceo", "Respecting the pause. No video this slot.")
        team.finish("skipped", "paused by owner")
        return
    if control.get("topics"):
        team.say("mgmt", f"Owner asked for: {control['topics'][0]}. Trends, build ideas around it.", to="trends")
    elif queue and not args.dry_run:
        team.say("mgmt", f"Using the next checked script from the queue ({len(queue)} waiting).", to="video")
    elif not args.dry_run and paid:
        team.say("mgmt", "No checked scripts waiting. Trends, find today's ideas.", to="trends")
    if not args.dry_run and paid and len(queue) < int(tm.get("min_queue", 3)):
        team.say("mgmt", f"Queue is low ({len(queue)}). The daily script task should top it up.", to="ceo", kind="warn")

    # ---- Trends: news desk + social desk run every slot (cached daily) ------
    desks = ""
    if not args.dry_run and paid:
        from .trends_scan import desks_run
        desks = desks_run(team, cfg)

    # ---- Trends + Video Dev: the script -------------------------------------
    if args.dry_run:
        script = json.load(open(args.script)) if args.script else DRY_SCRIPT
        team.say("ceo", f"Dry run brief: '{script['title']}'. Video Dev, make it with placeholders.", to="video")
        with team.work("video", "edit", "Making placeholder voice and art"):
            visuals, narration, words = dry_assets(workdir, script["scenes"], v)
    elif not paid:
        from . import free
        if not queue:
            team.say("mgmt", "Script queue is empty; nothing to post.", to="ceo", kind="alert")
            team.finish("skipped", "queue empty")
            return
        queued = queue[0]
        script = json.load(open(queued))
        team.say("ceo", f"Brief: '{script['title']}'. Video Dev, go.", to="video")
        with team.work("video", "voice", "Recording the free voice"):
            narration = os.path.join(workdir, "narration.mp3")
            full = " ".join(s["narration"].strip() for s in script["scenes"])
            fv = cfg.get("free", {})
            words = free.tts(full, narration, fv.get("voice", "en-US-AndrewMultilingualNeural"), fv.get("rate", "+8%"))
        with team.work("video", "visuals", "Finding stock footage"):
            used, visuals = set(), []
            for i, s in enumerate(script["scenes"]):
                p = os.path.join(workdir, f"scene{i:02d}.mp4")
                visuals.append(free.stock_clip(s.get("stock_query") or s["visual"], p, used))
    else:
        from . import checker, scout, writer
        if args.script_file:
            script = json.load(open(args.script_file))
            team.say("mgmt", f"Owner picked this script: {os.path.basename(args.script_file)}.", to="video")
        elif queue and not control.get("topics"):
            queued = queue[0]
            script = json.load(open(queued))
        else:
            with team.work("trends", "trends", "Scanning X, world news and conspiracy chatter"):
                ideas = scout.scout(cfg, history, control.get("topics", []), desks)
                if control.get("topics"):
                    ideas = ("OWNER REQUEST, use this topic: " + control["topics"][0] + "\n\n" + ideas)
            first = next((l.strip() for l in ideas.splitlines() if l.strip()[:2].rstrip(".").isdigit()), "")
            team.say("trends", f"Today's board is ready. Top pick: {first[:140]}", to="ceo")
            team.say("ceo", "Good. Video Dev, pick the craziest one we can back with real science.", to="video")
            with team.work("video", "script", "Writing and fact-checking the script"):
                script = writer.write_script(cfg, ideas, history)
                verdict = checker.check(cfg, script)
                if not verdict["approved"]:
                    team.say("video", f"Fact check rejected it: {'; '.join(verdict['issues'])[:200]}. Rewriting.")
                    script = writer.write_script(cfg, ideas + "\n\nDo NOT use: " + script["topic"], history)
                    verdict = checker.check(cfg, script)
                    if not verdict["approved"]:
                        telegram.send("Checker blocked today's video: " + "; ".join(verdict["issues"]))
                        raise SystemExit(1)
                script = verdict["script"]
            if verdict["issues"]:
                team.say("video", "Fact check fixed: " + "; ".join(verdict["issues"])[:240])
            if control.get("topics"):
                control["topics"].pop(0)
                telegram.save_state(control)
        script = apply_variant(cfg, script, args.variant)
        if script.get("hook_variant") == "surprise":
            team.say("mgmt", "A/B test: this one is the 'wait till the end for the big surprise' version.", to="video")
        team.set(topic=script.get("topic", ""), title=script["title"])
        team.say("video", f"Script locked: '{script['title']}' ({script.get('topic_type', 'science')}, "
                 f"{len(script['scenes'])} scenes).", to="ceo")
        est = estimate_cost(cfg, script)
        if est > float(tm.get("budget_per_video", 0.35)):
            team.say("mgmt", f"Estimated ${est:.2f} for this video, over the ${tm.get('budget_per_video')} budget.",
                     to="ceo", kind="warn")
        else:
            team.say("mgmt", f"Budget OK: about ${est:.2f} for this video.", to="ceo")
        team.say("ceo", "Approved. Video Dev, record and build it.", to="video")
        with team.work("video", "voice", "Recording the narrator"):
            narration, words = _voice(cfg, script, workdir)
        team.say("video", f"Voice done ({len(words)} words timed).", to="ops")
        with team.work("video", "visuals", "Drawing maps and picture cards"):
            visuals = _visuals(cfg, script, workdir, history, narration, words)
        team.say("video", f"{sum(1 for x in visuals if x)} picture cards ready, maps next.", to="ops")

    team.set(topic=script.get("topic", ""), title=script["title"])
    with team.work("video", "edit", "Flying the map camera and cutting the video"):
        with open(os.path.join(workdir, "script.json"), "w") as f:
            json.dump(script, f, indent=2)
        final = os.path.join(workdir, "final.mp4")
        headline = script.get("headline") or script["title"]
        snd = cfg.get("sound") or {}
        if not args.dry_run and (snd.get("effects") == "elevenlabs" or snd.get("music")):
            from . import eleven
            eleven.ensure_sound(cfg)
        from . import mapcam
        mapcam.SATELLITE = bool(v.get("satellite", True))
        mapcam.CLOUDS = bool(v.get("satellite_clouds", True))
        assemble.build(workdir, script["scenes"], visuals, narration, words, final, v["width"], v["height"],
                       headline=headline, brand=cfg["channel"].get("name", ""),
                       text_style=v.get("text_style", "breaking"), hook_text=script.get("hook_text", ""),
                       visual_mode=v.get("visual_mode", "images"),
                       effects=snd.get("effects", "builtin"), use_music=bool(snd.get("music", False)),
                       music_dir=snd.get("music_dir", "assets/music"), music_volume=float(snd.get("music_volume", 0.10)))
    from . import mapcam as _mc
    if _mc.CREDIT and _mc.CREDIT not in script.get("photo_credits", ""):
        script["photo_credits"] = (script.get("photo_credits", "") + "\n" + _mc.CREDIT).strip()
    try:
        secs = assemble.probe_duration(final)
        team.say("video", f"Video cut: {secs:.0f} seconds. Marketing, it's yours.", to="mkt")
    except Exception:
        team.say("video", "Video cut. Marketing, it's yours.", to="mkt")
    print(f"Video ready: {final}")

    # ---- Marketing packages it; CEO signs off; Marketing posts ---------------
    from . import marketing
    with team.work("mkt", "marketing", "Title, hashtags and captions"):
        script, notes = marketing.package(cfg, script, team if (paid and not args.dry_run) else None)
        with open(os.path.join(workdir, "script.json"), "w") as f:
            json.dump(script, f, indent=2)
    team.set(title=script["title"])
    team.say("mkt", f"Packaged as '{script['title']}' with #{' #'.join(script['hashtags'][:4])}"
             + (f" ({'; '.join(notes)})" if notes else "") + ".", to="ceo")

    links = []
    if args.dry_run or args.no_post:
        team.say("ceo", "Signed off as a test. Nothing posts; the video is saved for review.")
    else:
        team.say("ceo", "Signed off. Marketing, publish it.", to="mkt")
        from . import publish
        wanted = lane.get("platforms") or ["youtube", "tiktok", "instagram"]
        if os.environ.get("PLATFORMS"):  # one-off override from the Run workflow form
            wanted = [p.strip().lower() for p in os.environ["PLATFORMS"].split(",") if p.strip()]
        platforms = [p for p in ("youtube", "tiktok", "instagram") if pub.get(p) and p in wanted]
        if not platforms:
            team.say("mgmt", f"No platform is switched on for the {args.lane} lane. Nothing to post.", to="ceo", kind="alert")
            team.finish("skipped", "no platforms for lane")
            return
        with team.work("mkt", "post", "Posting to " + ", ".join(platforms)):
            try:
                if pub.get("service", "uploadpost") == "uploadpost":
                    res = publish.uploadpost(final, script, platforms, pub.get("ai_disclosure", True),
                                             pub.get("youtube_privacy", "public"),
                                             pub.get("tiktok_privacy", "PUBLIC_TO_EVERYONE"))
                    links.append(f"posted to {', '.join(platforms)}: {res.get('request_id') or res.get('post_id') or 'ok'}")
                else:
                    # direct: each platform's own free API (no Upload-Post). One platform failing
                    # doesn't stop the others; the run still reports the failure at the end.
                    tags = [t.lstrip("#") for t in script["hashtags"]]
                    errors = []
                    for p in platforms:
                        try:
                            if p == "youtube":
                                links.append(publish.youtube_upload(final, script["title"], script["description"], tags,
                                             pub.get("youtube_privacy", "public"), pub.get("ai_disclosure", True)))
                            elif p == "instagram":
                                from . import instagram
                                links.append(instagram.reel(final, instagram.video_caption(
                                    script, cfg.get("marketing", {}).get("follow_line", ""))))
                            elif p == "tiktok":
                                links.append(publish.tiktok_upload(final, script["captions"]["tiktok"],
                                             pub.get("tiktok_privacy", "PUBLIC_TO_EVERYONE"), pub.get("ai_disclosure", True)))
                        except Exception as e:
                            errors.append(f"{p}: {e}")
                            print(f"{p} posting failed: {e}", file=sys.stderr)
                    if errors:
                        telegram.send(f"Posted '{script['title']}' with problems: " + "; ".join(errors)
                                      + (f". Live: {', '.join(links)}" if links else ""))
                        if not links:
                            raise RuntimeError("; ".join(errors))
                telegram.send_video(final, f"Posted: {script['title']}")
            except Exception as e:
                print(f"Posting failed: {e}", file=sys.stderr)
                telegram.send(f"Posting failed for '{script['title']}': {e}")
                team.finish("failed", f"posting failed: {str(e)[:120]}")
                raise
        team.say("mkt", "Live on " + ", ".join(platforms) + ".", to="ceo")
        print("\n".join(links))

    if queued and not args.no_post:
        os.makedirs("queue/done", exist_ok=True)
        shutil.move(queued, os.path.join("queue/done", os.path.basename(queued)))
    if not args.dry_run:
        history.append({"date": stamp, "topic": script["topic"], "title": script["title"],
                        "style": script.get("style", ""), "topic_type": script.get("topic_type", "science"),
                        "lane": args.lane, "hook_variant": script.get("hook_variant", "standard"),
                        "links": links})
        json.dump(history, open("history.json", "w"), indent=2)
    steps = team.status["run"]["steps"]
    slow = max(steps, key=lambda s: s.get("seconds", 0)) if steps else None
    team.say("ops", f"Run took {round(sum(s.get('seconds', 0) for s in steps))} s of work. "
             + (f"Slowest hand-off: {slow['step']} ({slow.get('seconds', 0):.0f} s)." if slow else ""), to="ceo")
    team.say("ceo", "Good work, team. See you next slot.")
    team.finish("posted" if links else "done", script["title"])


def _safe_main():
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # make sure the board shows the failure
        try:
            from .team import Team
            import json as _j
            st = _j.load(open("state/team/status.json"))
            if st["run"].get("state") == "running":
                t = Team.__new__(Team)
                t.enabled, t.run_id, t.status = True, st["run"]["id"], st
                t.status_path, t.log_path = "state/team/status.json", "state/team/events.jsonl"
                import time as _t
                t._t0 = _t.time()
                t.say("ceo", f"Run stopped: {str(e)[:160]}", kind="alert")
                t.finish("failed", str(e)[:120])
        except Exception:
            pass
        raise


if __name__ == "__main__":
    _safe_main()
