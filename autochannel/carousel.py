"""Daily Instagram photo carousel: "Places you have to visit in the world" cover, then for each of
5 places a satellite globe slide (arrow to the spot) followed by a real photo slide. 11 slides.

  python -m autochannel.carousel              # make and post one carousel
  python -m autochannel.carousel --no-post    # make the slides only (for review)
  python -m autochannel.carousel --dry-run    # offline test, placeholder photos, no keys

Content comes from queue/carousels/*.json (written by the daily script task). If that queue is
empty, Grok writes one. Each place gets a REAL photo (Wikimedia Commons, then Pexels), checked
by Grok vision; a camera-style AI picture is used only if no real photo passes. Text is drawn here.

Carousel JSON:
{"topic": "...", "caption": "Instagram caption (2-3 lines)", "hashtags": ["travel", ...],
 "places": [{"name": "Hallstatt", "country": "Austria", "lat": 47.56, "lon": 13.65,
             "line": "one true sentence about why it's worth the trip",
             "search": "optional photo search words, default 'name country'",
             "photo": "fallback picture prompt: the place, how it looks, time of day"} x5],
 "cover_photo": "picture prompt for the cover slide"}
"""
import argparse
import datetime as dt
import glob
import json
import os
import time
import re
import shutil
import sys

import yaml
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = os.path.join(ROOT, "assets", "fonts", "Poppins-ExtraBold.ttf")
HISTORY = "state/carousels.json"
YELLOW = (255, 214, 32)

SCHEMA_HINT = ('{"topic": str, "caption": str, "hashtags": [str], "cover_photo": str, '
               '"places": [{"name": str, "country": str, "line": str, "photo": str}]}')

DRY = {
    "topic": "Places that look unreal",
    "caption": "Five places that look photoshopped but are real. Which one is first on your list?",
    "hashtags": ["travel", "bucketlist", "travelgram", "wanderlust", "earth"],
    "cover_photo": "aerial view of turquoise lagoon and white sand islands",
    "places": [
        {"name": "Hallstatt", "country": "Austria", "lat": 47.56, "lon": 13.65, "line": "People have mined salt here for about 7,000 years.",
         "photo": "lakeside alpine village"},
        {"name": "Salar de Uyuni", "country": "Bolivia", "line": "After rain it becomes the world's largest mirror.",
         "photo": "salt flat mirror at sunset"},
        {"name": "Zhangjiajie", "country": "China", "line": "Sandstone pillars over 200 metres tall rise from the forest.",
         "photo": "misty stone pillars"},
        {"name": "Moraine Lake", "country": "Canada", "line": "Rock flour from glaciers turns the water this blue.",
         "photo": "turquoise mountain lake"},
        {"name": "Cappadocia", "country": "Turkey", "line": "Whole underground cities are carved into the soft rock.",
         "photo": "hot air balloons over fairy chimneys at sunrise"},
    ],
}


def _font(size):
    try:
        return ImageFont.truetype(FONT, size)
    except OSError:
        return ImageFont.load_default()


def _wrap(draw, text, font, width):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= width or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _fit(img, w, h):
    """Cover-crop any picture to w x h."""
    s = max(w / img.width, h / img.height)
    img = img.resize((max(w, round(img.width * s)), max(h, round(img.height * s))), Image.LANCZOS)
    x, y = (img.width - w) // 2, (img.height - h) // 2
    return img.crop((x, y, x + w, y + h))


def _shade(img, top=0.0, bottom=0.62):
    """Dark gradient so white text reads on any photo."""
    w, h = img.size
    grad = Image.new("L", (1, h))
    for y in range(h):
        f = y / h
        a = 0
        if f > 1 - bottom:
            a = int(235 * ((f - (1 - bottom)) / bottom) ** 1.3)
        if top and f < top:
            a = max(a, int(170 * (1 - f / top)))
        grad.putpixel((0, y), a)
    black = Image.new("RGB", (w, h), (0, 0, 0))
    return Image.composite(black, img, grad.resize((w, h)))


def _text(draw, xy, text, font, fill=(255, 255, 255), stroke=0, anchor="la"):
    draw.text(xy, text, font=font, fill=fill, stroke_width=stroke, stroke_fill=(0, 0, 0), anchor=anchor)


def cover_slide(photo, text, w, h, brand, n):
    img = _shade(_fit(photo, w, h).filter(ImageFilter.GaussianBlur(1.5)), top=0.0, bottom=0.85)
    d = ImageDraw.Draw(img)
    words = text.upper().split()
    big = _font(118)
    lines = _wrap(d, " ".join(words), big, w - 140)
    lh = 128
    y = h // 2 - (len(lines) * lh) // 2 + 60
    for i, ln in enumerate(lines):
        # the last line ("THE WORLD") in yellow, like the video headlines
        _text(d, (w // 2, y + i * lh), ln, big, YELLOW if i == len(lines) - 1 else (255, 255, 255), 6, "mm")
    _text(d, (w // 2, y + len(lines) * lh + 40), f"{n} PLACES  ·  SWIPE", _font(46), (230, 230, 230), 3, "mm")
    if brand:
        _text(d, (w // 2, h - 70), brand.upper(), _font(34), (210, 210, 210), 2, "mm")
    return img


def place_slide(photo, place, i, n, w, h, brand):
    img = _shade(_fit(photo, w, h), top=0.16, bottom=0.55)
    d = ImageDraw.Draw(img)
    _text(d, (60, 56), f"{i}/{n}", _font(54), YELLOW, 4)
    if brand:
        _text(d, (w - 60, 70), brand.upper(), _font(30), (220, 220, 220), 2, "ra")
    name = _font(104 if len(place["name"]) <= 14 else 80)
    name_lines = _wrap(d, place["name"].upper(), name, w - 120)
    body = _font(44)
    body_lines = _wrap(d, place.get("line", ""), body, w - 120)
    y = h - 90 - len(body_lines) * 58 - 70 - len(name_lines) * (name.size + 6)
    for ln in name_lines:
        _text(d, (60, y), ln, name, (255, 255, 255), 5)
        y += name.size + 6
    _text(d, (62, y + 14), place.get("country", "").upper(), _font(46), YELLOW, 3)
    y += 86
    for ln in body_lines:
        _text(d, (60, y), ln, body, (240, 240, 240), 2)
        y += 58
    return img


def _history():
    return json.load(open(HISTORY)) if os.path.exists(HISTORY) else []


def write_with_grok(cfg, history, n):
    from . import grok
    used = sorted({p for h in history for p in h.get("places", [])})
    text = grok.chat(cfg["models"].get("scout", "grok-4.7"),
                     "You plan viral Instagram travel carousels. Return only valid JSON: " + SCHEMA_HINT,
                     f"Pick {n} real places in different countries that look unreal or are among the most "
                     f"luxurious or craziest places on Earth, each one worth a trip. "
                     f"Do not use: {', '.join(used[-150:]) or 'none'}.\n"
                     "For each: name, country, one true, specific sentence (a number or record if possible, "
                     "under 16 words), and a photo prompt describing the place (no people, no text). "
                     "Caption: 2 short lines ending with a question for comments. 6-10 hashtags without #.",
                     temperature=0.9)
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0) if m else text)


def photo(cfg, prompt, path, dry, w, h, k, query=None, subject=None, used=None, found=None, wiki=None):
    """Real photo (Wikimedia Commons / Pexels, checked by Grok vision); camera-style AI only as a last resort."""
    if dry:
        img = Image.new("RGB", (w, h), [(30, 60, 110), (20, 100, 90), (110, 60, 30), (70, 30, 100),
                                        (20, 80, 40), (100, 30, 50)][k % 6])
        d = ImageDraw.Draw(img)
        for r in range(0, 1400, 70):
            d.ellipse([w // 2 - r, h // 3 - r, w // 2 + r, h // 3 + r], outline=(255, 255, 255), width=2)
        return img
    from . import photos
    hit = photos.find(cfg, query or prompt, path, subject=subject or prompt, ai_prompt=prompt,
                      aspect="3:4", used=used, wiki_title=wiki)
    if found is not None:
        found.append(hit)
    return Image.open(hit["path"]).convert("RGB")


def _direct(cfg):
    return (cfg.get("publish") or {}).get("service", "uploadpost") == "direct"


def slide_cap(cfg):
    """Instagram's own API takes at most 10 slides; Upload-Post took 20."""
    return int((cfg.get("publish") or {}).get("instagram_max_slides", 10)) if _direct(cfg) else 20


def post(files, caption, tags, idem, first_comment="", cfg=None):
    if cfg is not None and _direct(cfg):
        from . import instagram
        link = instagram.carousel(files, (caption + "\n\n" + " ".join("#" + t for t in tags[:5]))[:2200])
        return {"post_id": link}
    import requests
    data = [("user", os.environ["UPLOADPOST_USER"]), ("platform[]", "instagram"),
            ("instagram_description", (caption + "\n\n" + " ".join("#" + t for t in tags[:5]))[:2200]),  # IG max 5 hashtags
            ("title", caption[:200]), ("is_ai_generated", "true"), ("async_upload", "true")]
    if first_comment:
        data.append(("instagram_first_comment", first_comment[:2200]))
    handles = [open(f, "rb") for f in files]
    try:
        r = requests.post("https://api.upload-post.com/api/upload_photos", timeout=900,
                          headers={"Authorization": f"Apikey {os.environ['UPLOADPOST_API_KEY']}",
                                   "Idempotency-Key": idem},
                          data=data,
                          files=[("photos[]", (os.path.basename(f), h, "image/jpeg")) for f, h in zip(files, handles)])
    finally:
        for h in handles:
            h.close()
    js = r.json() if r.headers.get("content-type", "").startswith("application/json") else {"text": r.text}
    if not r.ok or js.get("success") is False:
        raise RuntimeError(f"Upload-Post photos failed ({r.status_code}): {js}")
    return js


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-post", action="store_true")
    ap.add_argument("--file", default=os.environ.get("SCRIPT_FILE", ""), help="make this exact carousel file")
    ap.add_argument("--kind", default="spotlight" if os.environ.get("LANE") == "spotlight" else "places",
                    choices=["places", "spotlight"])
    args = ap.parse_args()
    cfg = yaml.safe_load(open(args.config))
    if args.kind == "spotlight":
        return spotlight_main(cfg, args)
    cc = cfg.get("carousel") or {}
    w, h, n = int(cc.get("width", 1080)), int(cc.get("height", 1350)), int(cc.get("places", 5))
    n = min(n, (slide_cap(cfg) - 1) // 2)  # cover + 2 slides per place must fit (10 -> 4 places)
    brand = cfg["channel"].get("name", "")
    history = _history()
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M%S")
    workdir = os.path.join("out", stamp + "-carousel")
    os.makedirs(workdir, exist_ok=True)

    queued = None
    if args.dry_run:
        plan = DRY
    elif args.file:
        plan = json.load(open(args.file))
    else:
        queue = sorted(glob.glob(os.path.join(cc.get("queue", "queue/carousels"), "*.json")))
        if queue:
            queued = queue[0]
            plan = json.load(open(queued))
            print(f"Carousel from queue: {queued}")
        else:
            print("Carousel queue empty, Grok is writing one")
            plan = write_with_grok(cfg, history, n)
    places = plan["places"][:n]
    if len(places) < n:
        raise SystemExit(f"Carousel needs {n} places, got {len(places)}")

    files, used, found = [], set(), []
    cover_prompt = plan.get("cover_photo") or places[0]["photo"]
    last = places[-1]  # the cover teases the last place, so it never sits right before its own slide
    cover_query = plan.get("cover_search") or last.get("search") or f"{last['name']} {last['country']}"
    img = cover_slide(photo(cfg, cover_prompt, os.path.join(workdir, "raw0.jpg"), args.dry_run, w, h, 0,
                            query=cover_query, subject=f"a beautiful view of {last['name']}",
                            used=set(), found=found, wiki=last.get("wiki") or last["name"]),
                      cc.get("cover_text", "PLACES YOU HAVE TO VISIT IN THE WORLD"), w, h, brand, n)
    files.append(os.path.join(workdir, "slide01.jpg"))
    img.save(files[-1], quality=92)
    from . import globe
    for i, p in enumerate(places, 1):
        # globe slide first: satellite view of Earth, country lit up, arrow pointing at the place
        lat, lon = p.get("lat"), p.get("lon")
        c = globe.find_country(p.get("country"))
        if lat is None or lon is None:
            if not c:
                raise SystemExit(f"No coordinates for {p['name']} and unknown country '{p.get('country')}'")
            lat, lon = globe.country_center(c)
        files.append(os.path.join(workdir, f"slide{len(files) + 1:02d}.jpg"))
        globe.globe_slide(float(lat), float(lon), p["name"], p.get("country", ""), w, h, country=c,
                          tag=f"{i}/{n}", brand=brand).save(files[-1], quality=92)
        try:
            raw = photo(cfg, f"{p['photo']}, {p['name']}, {p['country']}",
                        os.path.join(workdir, f"raw{i}.jpg"), args.dry_run, w, h, i,
                        query=p.get("search") or f"{p['name']} {p['country']}",
                        subject=f"{p['name']} in {p['country']}", used=used, found=found,
                        wiki=p.get("wiki") or p["name"])
        except Exception as e:
            raise SystemExit(f"Photo for {p['name']} failed: {e}")
        files.append(os.path.join(workdir, f"slide{len(files) + 1:02d}.jpg"))
        place_slide(raw, p, i, n, w, h, brand).save(files[-1], quality=92)
    with open(os.path.join(workdir, "carousel.json"), "w") as f:
        json.dump(plan, f, indent=2)
    print(f"Carousel ready: {len(files)} slides in {workdir}")

    tags = [re.sub(r"[^a-z0-9]", "", t.lower()) for t in plan.get("hashtags", [])][:10]
    caption = plan.get("caption", "").strip() or cc.get("cover_text", "").title()
    from .photos import credits_line
    credit = credits_line(found)
    if credit:
        caption += "\n\n" + credit
    link = ""
    if not (args.dry_run or args.no_post):
        from . import telegram
        try:
            res = post(files, caption, tags, os.path.basename(workdir), cfg=cfg)
            link = res.get("request_id") or res.get("post_id") or "ok"
            print(f"Posted carousel to Instagram: {link}")
            telegram.send(f"Posted carousel: {plan.get('topic', '')} ({', '.join(p['name'] for p in places)})")
        except Exception as e:
            print(f"Posting failed: {e}", file=sys.stderr)
            telegram.send(f"Carousel posting failed: {e}")
            raise
        if queued:
            os.makedirs("queue/done", exist_ok=True)
            shutil.move(queued, os.path.join("queue/done", os.path.basename(queued)))
        history.append({"date": stamp, "topic": plan.get("topic", ""),
                        "places": [p["name"] for p in places], "link": link})
        os.makedirs(os.path.dirname(HISTORY), exist_ok=True)
        json.dump(history, open(HISTORY, "w"), indent=2)



# ---------------------------------------------------------------------------------------------
# Spotlight carousel: one place, satellite cover + up to 19 beautiful real photos (20 slides).
# JSON in queue/spotlights/: {"type": "spotlight", "place": "Lofoten", "country": "Norway",
#   "lat": 68.2, "lon": 14.0, "category": "Lofoten" (Wikimedia Commons category),
#   "caption": "what/where it is + the story behind it, ending 'Have you visited here?'",
#   "hashtags": [...]}
# ---------------------------------------------------------------------------------------------
SPOT_TEXT = "THIS MIGHT BE THE MOST BEAUTIFUL PART OF OUR PLANET"
SPOT_BAD = r"(museum|painting|digibok|kanstad|drawing|engraving|postcard|lithograph|nasjonalbiblioteket|\bNG\.M\b|"\
           r"archive|1[89]\d\d|museet|interior|selfie|portrait|wedding|food)"


def spotlight_cover(photo_img, lat, lon, place, country, w, h, brand):
    from . import globe
    import math
    bg = _fit(photo_img, w, h).filter(ImageFilter.GaussianBlur(18))
    bg = Image.blend(bg, Image.new("RGB", (w, h), (2, 6, 18)), 0.62).convert("RGBA")
    d = ImageDraw.Draw(bg)
    big = _font(78)
    lines = _wrap(d, SPOT_TEXT, big, w - 120)
    y = 70
    for i, ln in enumerate(lines):
        _text(d, (w // 2, y), ln, big, YELLOW if "BEAUTIFUL" in ln else (255, 255, 255), 5, "ma")
        y += 88
    # satellite globe, lower left
    R = 300
    cx, cy = 360, y + 80 + R
    lat0, lon0 = max(-45.0, min(45.0, lat * 0.85)), lon
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([cx - R - 20, cy - R - 20, cx + R + 20, cy + R + 20], fill=(70, 150, 255, 120))
    bg.alpha_composite(glow.filter(ImageFilter.GaussianBlur(22)))
    bg.alpha_composite(globe._render_globe(lat0, lon0, R), (cx - R, cy - R))
    px, py, _ = globe._project(lat, lon, lat0, lon0, R, cx, cy)
    d = ImageDraw.Draw(bg)
    for r, a in ((30, 80), (19, 150)):
        d.ellipse([px - r, py - r, px + r, py + r], outline=YELLOW + (a,), width=5)
    d.ellipse([px - 10, py - 10, px + 10, py + 10], fill=YELLOW, outline=(0, 0, 0), width=3)
    # high-res photo card, right, with a line from the pin
    cw, chh = 470, 588
    card = _fit(photo_img, cw, chh)
    m = Image.new("L", (cw, chh), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, cw - 1, chh - 1), 28, fill=255)
    frame = Image.new("RGBA", (cw + 16, chh + 16), (0, 0, 0, 0))
    ImageDraw.Draw(frame).rounded_rectangle((0, 0, cw + 15, chh + 15), 34, fill=(255, 255, 255, 255))
    frame.paste(card, (8, 8), m)
    fx, fy = w - cw - 16 - 50, cy - (chh + 16) // 2 + 40
    d.line([(px, py), (fx + 4, fy + (chh + 16) // 2)], fill=YELLOW, width=6)
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((fx + 10, fy + 16, fx + cw + 26, fy + chh + 32), 34, fill=(0, 0, 0, 150))
    bg.alpha_composite(sh.filter(ImageFilter.GaussianBlur(14)))
    bg.alpha_composite(frame, (fx, fy))
    d = ImageDraw.Draw(bg)
    _text(d, (w // 2, h - 120), "SWIPE TO SEE IT", _font(44), (235, 235, 235), 3, "mm")
    if brand:
        _text(d, (w // 2, h - 62), brand.upper(), _font(30), (200, 200, 200), 2, "mm")
    return bg.convert("RGB")


def spotlight_slide(photo_img, i, n, w, h, brand):
    img = _fit(photo_img, w, h)
    d = ImageDraw.Draw(img)
    _text(d, (w - 40, 40), f"{i}/{n}", _font(32), (255, 255, 255), 3, "ra")
    return img


def make_spotlight(cfg, plan, workdir, dry=False, n_photos=19, w=1080, h=1350, brand=""):
    from . import photos
    subject = f"{plan['place']} in {plan['country']}"
    cands = [] if dry else photos.category_files(plan.get("category") or plan["place"])
    cands = [c for c in cands if not re.search(SPOT_BAD, c["title"], re.I)]
    if not dry and len(cands) < n_photos:
        try:
            cands += photos.pexels(f"{plan['place']} {plan['country']}", limit=40)
        except Exception as e:
            print(f"    pexels failed: {e}")
    # Rate up to ~3x as many photos as needed, keep the best (score >= 7), best first.
    rated, misses, switched, k = [], 0, False, 0
    budget = n_photos * 4 + 6
    while k < len(cands) and budget > 0 and sum(1 for r in rated if r["score"] >= 8) < n_photos:
        c = cands[k]
        k += 1
        budget -= 1
        p = os.path.join(workdir, f"cand{k:03d}.jpg")
        sc = photos.fetch(cfg, c, p, subject, score=True)
        if sc == -1:
            misses += 1
            budget += 1  # a throttled download doesn't use up the rating budget
            print(f"    download failed: {c['title'][:80]}")
            if misses >= 25:
                print("    too many failed downloads, stopping")
                break
            if misses % 5 == 0:  # Wikimedia is throttling us: wait it out, then carry on
                print("    Wikimedia is busy, pausing 60 s")
                time.sleep(60)
        else:
            sc = 7 if sc is None else sc  # no key (local preview): keep it
            rated.append({**c, "path": p, "score": sc})
            print(f"    {sc}/10  {c['source']} {c['title'][:80]}")
            misses = 0 if sc >= 7 else misses + 1
        if misses >= 8 and not switched and not dry:  # Commons throttling or poor picks: try Pexels too
            switched = True
            try:
                extra = photos.pexels(f"{plan['place']} {plan['country']}", limit=40)
            except Exception as e:
                extra = []
                print(f"    pexels failed: {e}")
            print(f"    adding Pexels ({len(extra)} photos)")
            cands = cands[:k] + extra + cands[k:]
            budget += len(extra)
    good = sorted([r for r in rated if r["score"] >= 7], key=lambda r: -r["score"])
    chosen = good[:n_photos]
    print(f"    kept {len(chosen)} of {len(rated)} rated photos")
    if dry:
        for k in range(n_photos):
            p = os.path.join(workdir, f"raw{k + 1:02d}.jpg")
            photo(cfg, "", p, True, w, h, k).save(p)
            chosen.append({"path": p, "credit": "", "url": p})
    if len(chosen) < 9:
        raise SystemExit(f"Only {len(chosen)} good photos of {subject}; skipping (needs at least 9)")
    lat, lon = plan.get("lat"), plan.get("lon")
    if lat is None or lon is None:
        from . import globe
        lat, lon = globe.country_center(globe.find_country(plan["country"]))
    files = [os.path.join(workdir, "slide01.jpg")]
    spotlight_cover(Image.open(chosen[0]["path"]).convert("RGB"), float(lat), float(lon), plan["place"],
                    plan["country"], w, h, brand).save(files[0], quality=93)
    total = len(chosen) + 1
    for k, c in enumerate(chosen, 2):
        files.append(os.path.join(workdir, f"slide{k:02d}.jpg"))
        spotlight_slide(Image.open(c["path"]).convert("RGB"), k, total, w, h, brand).save(files[-1], quality=93)
    return files, chosen


SPOT_HISTORY = "state/spotlights.json"


def write_spotlight_with_grok(cfg, used):
    from . import grok
    text = grok.chat(cfg["models"].get("scout", "grok-4.7"),
                     "You plan viral Instagram travel carousels. Return only valid JSON: "
                     '{"place": str, "country": str, "lat": float, "lon": float, "category": str, '
                     '"caption": str, "hashtags": [str]}',
                     "Pick ONE breathtaking real place on Earth (a region, national park, island, lake, "
                     "mountain range or famous natural site) that has hundreds of photos on Wikimedia "
                     f"Commons. Do not use: {', '.join(used[-200:]) or 'none'}. category = its exact "
                     "Wikimedia Commons category name. caption = 3-5 short sentences: what and where it "
                     "is, how it formed or the story behind it, one surprising true fact, and end exactly "
                     "with 'Have you visited here?'. 8-12 hashtags without #.", temperature=0.9)
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0) if m else text)


def spotlight_main(cfg, args):
    cc = cfg.get("carousel") or {}
    sp = cfg.get("spotlight") or {}
    w, h = int(cc.get("width", 1080)), int(cc.get("height", 1350))
    brand = cfg["channel"].get("name", "")
    hist = json.load(open(SPOT_HISTORY)) if os.path.exists(SPOT_HISTORY) else []
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M%S")
    workdir = os.path.join("out", stamp + "-spotlight")
    os.makedirs(workdir, exist_ok=True)
    queued = None
    if args.dry_run:
        plan = {"place": "Lofoten", "country": "Norway", "lat": 68.2, "lon": 14.0, "category": "Lofoten",
                "caption": "Test. Have you visited here?", "hashtags": ["travel"]}
    elif args.file:
        plan = json.load(open(args.file))
    else:
        queue = sorted(glob.glob(os.path.join(sp.get("queue", "queue/spotlights"), "*.json")))
        if queue:
            queued = queue[0]
            plan = json.load(open(queued))
        else:
            print("Spotlight queue empty, Grok is picking a place")
            plan = write_spotlight_with_grok(cfg, [x["place"] for x in hist])
    files, chosen = make_spotlight(cfg, plan, workdir, args.dry_run, min(int(sp.get("photos", 19)), slide_cap(cfg) - 1), w, h, brand)
    with open(os.path.join(workdir, "spotlight.json"), "w") as f:
        json.dump({**plan, "photos": [c.get("page") or c.get("url") for c in chosen]}, f, indent=2)
    print(f"Spotlight ready: {len(files)} slides of {plan['place']} in {workdir}")
    caption = plan["caption"].strip()
    if "Have you visited here?" not in caption:
        caption += "\n\nHave you visited here?"
    tags = [re.sub(r"[^a-z0-9]", "", t.lower()) for t in plan.get("hashtags", [])][:12]
    from .photos import credits_line
    credit = credits_line(chosen)
    if credit:  # owner: no sources in the comments; licence credit goes at the end of the caption
        caption += "\n\n" + credit
    if args.dry_run or args.no_post:
        return
    from . import telegram
    res = post(files, caption, tags, os.path.basename(workdir), cfg=cfg)
    telegram.send(f"Posted spotlight carousel: {plan['place']} ({len(files)} slides)")
    if queued:
        os.makedirs("queue/done", exist_ok=True)
        shutil.move(queued, os.path.join("queue/done", os.path.basename(queued)))
    hist.append({"date": stamp, "place": plan["place"], "country": plan["country"],
                 "link": res.get("request_id") or res.get("post_id") or "ok"})
    os.makedirs("state", exist_ok=True)
    json.dump(hist, open(SPOT_HISTORY, "w"), indent=2)


if __name__ == "__main__":
    main()
