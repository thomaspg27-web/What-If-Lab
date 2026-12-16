"""Real photos for picture cards and carousel slides.

Order: the main photo of the Wikipedia article (free-licence Commons files only) -> Wikimedia
Commons search (free licence) -> Pexels
(free stock photos) -> Grok picture in a high-end camera style (only if no real photo fits).
Every real photo is checked by Grok vision ("does this really show X?") before it is used,
so a wrong or silly picture is skipped instead of posted.

find(cfg, query, path, subject=...) -> {"path", "source", "credit", "url"}
"""
import base64
import os
import re
import time

import requests

# Wikimedia throttles bots hard unless the User-Agent has contact info. Set the WIKIMEDIA_CONTACT
# secret (an email or URL) to be treated as a well-behaved bot.
UA = {"User-Agent": "WhatIfLabBot/1.0 (automated educational video pipeline"
      + (f"; {os.environ['WIKIMEDIA_CONTACT']}" if os.environ.get("WIKIMEDIA_CONTACT") else "") + ")"}
_last = [0.0]
COMMONS = "https://commons.wikimedia.org/w/api.php"
OK_LICENSES = re.compile(r"^(cc0|public domain|pd\b|pd-)", re.I)  # owner 2026-12-16: no credit lines anywhere, so only files that need no attribution
BAD_TITLE = re.compile(r"\b(map|logo|flag|coat of arms|diagram|chart|plan|svg|drawing|sketch|stamp|coin|"
                       r"poster|seal|icon|graph|locator|emblem|signature|scan|document|text)\b", re.I)
CAMERA = ("professional photograph shot on a Canon EOS R5 with an 85mm f/1.4 lens, natural light, "
          "true-to-life colours, sharp focus, high-end editorial look, realistic, no text, no watermark")


_pace = [1.0]  # seconds between requests; grows when Wikimedia says 429, shrinks again after successes


def _download(url, path, waits=(0, 4, 10)):
    for wait in waits:
        time.sleep(max(wait, _pace[0] - (time.time() - _last[0])))
        _last[0] = time.time()
        r = requests.get(url, headers=UA, timeout=120)
        if r.status_code != 429:
            _pace[0] = max(1.0, _pace[0] * 0.9)
            break
        _pace[0] = min(12.0, _pace[0] * 2)  # throttled: slow right down
        ra = r.headers.get("Retry-After", "")
        if ra.isdigit():
            time.sleep(min(60, int(ra)))
    r.raise_for_status()
    with open(path, "wb") as f:
        f.write(r.content)
    return path


def commons(query, min_w=2400, limit=12):
    """Real photos from Wikimedia Commons with a free licence, best match first."""
    js = {}
    for wait in (0, 4, 10, 20, 40):  # Wikimedia rate-limits shared IPs; back off and retry
        time.sleep(wait)
        try:
            r = requests.get(COMMONS, headers=UA, timeout=60, params={
                "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
                "gsrsearch": f"{query} filetype:bitmap", "gsrlimit": limit, "prop": "imageinfo",
                "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1600, "maxlag": 5})
            js = r.json()
        except ValueError:
            continue
        if "error" not in js:
            break
    else:
        raise RuntimeError("Wikimedia Commons busy, tried 5 times")
    pages = sorted((js.get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    out = []
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        meta = ii.get("extmetadata") or {}
        lic = (meta.get("LicenseShortName") or {}).get("value", "")
        title = p.get("title", "")
        if ii.get("mime") not in ("image/jpeg", "image/png") or ii.get("width", 0) < min_w:
            continue
        if BAD_TITLE.search(title) or not OK_LICENSES.search(lic.strip()):
            continue
        artist = re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value", "")).strip()[:60]
        pd = bool(re.match(r"^(cc0|public domain|pd)", lic, re.I))
        out.append({"url": ii.get("thumburl") or ii["url"], "page": ii.get("descriptionurl", ""),
                    "title": title, "source": "Wikimedia Commons",
                    "credit": "" if pd else f"{artist or 'Unknown'} / Wikimedia Commons ({lic})"})
    return out


def wikipedia_lead(query, min_w=2000):
    """The main photo of the Wikipedia article named `query` (e.g. 'Hallstatt', 'Burj Khalifa').
    Only files hosted on Wikimedia Commons are used: Commons holds free-licence files only, while
    files kept on Wikipedia itself are often 'fair use' and not ours to post."""
    from urllib.parse import quote, unquote
    title = quote(query.strip().replace(" ", "_"), safe="")
    for wait in (0, 3, 8, 20):  # Wikipedia also rate-limits busy shared IPs
        time.sleep(wait)
        r = requests.get(f"https://en.wikipedia.org/api/rest_v1/page/summary/{title}", headers=UA, timeout=30)
        if r.status_code != 429:
            break
    if r.status_code != 200:
        return []
    js = r.json()
    img = js.get("originalimage") or {}
    src = (img.get("source") or "").split("?")[0]
    if js.get("type") != "standard" or "/wikipedia/commons/" not in src or img.get("width", 0) < min_w:
        return []
    if not src.lower().endswith((".jpg", ".jpeg", ".png")):
        return []
    after = src.split("/wikipedia/commons/", 1)[1]
    if after.startswith("thumb/"):  # thumb/b/b0/Name.jpg/3840px-Name.jpg
        bits = after[len("thumb/"):].split("/")
        path_part = "/".join(bits[:3])
    else:                            # b/b0/Name.jpg
        path_part = "/".join(after.split("/")[:3])
    fname = unquote(path_part.rsplit("/", 1)[-1])
    credit, page = f"Wikimedia Commons ({fname})", f"https://commons.wikimedia.org/wiki/File:{quote(fname)}"
    try:  # author + licence for the credit line (a title lookup, not a search)
        m = requests.get(COMMONS, headers=UA, timeout=30, params={
            "action": "query", "format": "json", "titles": f"File:{fname}", "prop": "imageinfo",
            "iiprop": "extmetadata"}).json()
        meta = next(iter(m["query"]["pages"].values()))["imageinfo"][0]["extmetadata"]
        lic = (meta.get("LicenseShortName") or {}).get("value", "")
        artist = re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value", "")).strip()[:60]
        credit = "" if re.match(r"^(cc0|public domain|pd)", lic, re.I) else f"{artist or 'Unknown'} / Wikimedia Commons ({lic})"
    except Exception:
        return []  # licence unknown: skip it (owner: no credit lines, so attribution-free files only)
    if credit:
        return []  # CC BY / BY-SA needs a credit line, which the owner doesn't want
    base = "https://upload.wikimedia.org/wikipedia/commons/"
    if img.get("width", 0) > 2560:  # a standard 1920 px thumbnail instead of the huge original
        name = path_part.rsplit('/', 1)[-1]
        src = f"{base}thumb/{path_part}/2560px-{name}"
        alts = [f"{base}thumb/{path_part}/1920px-{name}"]  # standard size that is almost always cached
    else:
        src, alts = base + path_part, []
    return [{"url": src, "alts": alts, "page": page, "title": js.get("title", query), "source": "Wikipedia", "credit": credit}]


def _api(params, tries=6):
    """Commons API call with polite backoff (Wikimedia rate-limits busy shared IPs)."""
    for wait in (0, 5, 10, 20, 30, 45)[:tries]:
        time.sleep(wait)
        try:
            r = requests.get(COMMONS, headers=UA, timeout=60, params={"format": "json", "maxlag": 5, **params})
            js = r.json()
        except ValueError:
            continue
        if "error" not in js:
            return js
    raise RuntimeError("Wikimedia Commons busy")


def _thumbs(ii):
    """Standard-size thumbnail URLs (1920 first, 1280 fallback) for a Commons imageinfo record."""
    url = ii["url"].split("?")[0]
    after = url.split("/wikipedia/commons/", 1)[1]
    name = after.rsplit("/", 1)[-1]
    base = "https://upload.wikimedia.org/wikipedia/commons/thumb/" + after
    if ii.get("width", 0) <= 2560:
        return url, []
    return f"{base}/2560px-{name}", [f"{base}/1920px-{name}"]


def category_files(category, depth=1, min_side=1600, max_cats=8, enough=80):
    """Free-licence photos filed under a Commons category (and its sub-categories).
    Category membership is curated by people, so every file really is of that place."""
    cats, seen_cats, out, seen = [category], set(), [], set()
    level = 0
    while cats and level <= depth:
        nxt = []
        for cat in cats[:max_cats]:
            if cat in seen_cats or len(out) >= enough:
                continue
            seen_cats.add(cat)
            try:
                js = _api({"action": "query", "generator": "categorymembers", "gcmtitle": f"Category:{cat}",
                           "gcmtype": "file|subcat", "gcmlimit": 200, "prop": "imageinfo",
                           "iiprop": "url|size|mime|extmetadata",
                           "iiextmetadatafilter": "LicenseShortName|Artist"})
            except Exception as e:
                print(f"    category '{cat}' skipped: {e}")
                continue
            for p in (js.get("query") or {}).get("pages", {}).values():
                title = p.get("title", "")
                if title.startswith("Category:"):
                    sub = title[len("Category:"):]
                    if not BAD_TITLE.search(sub) and not re.search(r"(museum|people|maps|history|transport|"
                                                                     r"buildings|churches|ships|uploaded|interior)", sub, re.I):
                        nxt.append(sub)
                    continue
                ii = (p.get("imageinfo") or [{}])[0]
                meta = ii.get("extmetadata") or {}
                lic = (meta.get("LicenseShortName") or {}).get("value", "")
                if ii.get("mime") != "image/jpeg" or min(ii.get("width", 0), ii.get("height", 0)) < min_side:
                    continue
                ratio = ii["width"] / max(1, ii["height"])
                if not 0.55 <= ratio <= 1.8 or BAD_TITLE.search(title) or not OK_LICENSES.search(lic.strip()):
                    continue
                if title in seen:
                    continue
                seen.add(title)
                artist = re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value", "")).strip()[:60]
                pd = bool(re.match(r"^(cc0|public domain|pd)", lic, re.I))
                url, alts = _thumbs(ii)
                out.append({"url": url, "alts": alts, "page": ii.get("descriptionurl", ""), "title": title,
                            "source": "Wikimedia Commons", "pixels": ii["width"] * ii["height"],
                            "credit": "" if pd else f"{artist or 'Unknown'} / Wikimedia Commons ({lic})"})
        cats, level = nxt, level + 1
    out.sort(key=lambda c: -c["pixels"])  # biggest (usually best) photos first
    return out


def fetch(cfg, cand, path, subject, score=False):
    """Download one candidate and run the vision check. True/None = usable, False = rejected.
    With score=True returns the 0-10 beauty score instead (None if it can't be rated, -1 if the download failed)."""
    urls = [cand["url"]] + cand.get("alts", [])
    for k, u in enumerate(urls):
        try:
            _shrink(_download(u, path, (0,) if k < len(urls) - 1 else (0, 4, 10)), 2000)
            break
        except Exception:
            if k == len(cand.get("alts", [])):
                return -1 if score else False
    if score:
        return beauty_score(cfg, path, subject)
    return looks_right(cfg, path, subject) is not False


def pexels(query, limit=10):
    key = os.environ.get("PEXELS_API_KEY")
    if not key:
        return []
    r = requests.get("https://api.pexels.com/v1/search", headers={"Authorization": key}, timeout=60,
                     params={"query": query, "per_page": limit})
    r.raise_for_status()
    # Owner, 2026-12-16: 4K photos. Pexels originals are mostly 4000-6000 px; take ~4K versions.
    return [{"url": p["src"]["original"] + "?auto=compress&cs=tinysrgb&w=3840", "alts": [p["src"].get("large2x", "")],
             "page": p.get("url", ""), "title": p.get("alt", ""), "source": "Pexels", "credit": ""}
            for p in r.json().get("photos", []) if max(p.get("width", 0), p.get("height", 0)) >= 3000]


def looks_right(cfg, path, subject, context=""):
    """Grok vision: True if the photo clearly shows the subject and is a good, clean photo.
    Returns None when the check can't run (no key / model error)."""
    if not os.environ.get("XAI_API_KEY"):
        return None
    from . import grok
    model = cfg.get("models", {}).get("vision", "grok-4.3")
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    try:
        r = requests.post(f"{grok.API}/chat/completions", headers=grok._headers(), timeout=120, json={
            "model": model, "temperature": 0,
            "messages": [{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}", "detail": "low"}},
                {"type": "text", "text":
                    f"Is this a real, high-quality, beautiful photograph whose MAIN subject is: {subject}? "
                    + (f"It will be shown while a narrator says: \"{context}\". Answer NO unless it shows "
                       "exactly what that sentence is about (the same place, thing or event), not something "
                       "merely related. " if context else "") +
                    "Answer NO if it shows something else, if a car, person, crowd or random object is "
                    "the main subject, if it is a map, diagram, drawing, screenshot, collage, satellite or "
                    "space photo, black-and-white, old or "
                    "low-quality photo, has big text or a watermark, or is blurry, dark or ugly. "
                    "It should look good enough for a high-end travel and luxury Instagram page. "
                    "Reply with YES or NO only."}]}]})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip().upper().startswith("YES")
    except Exception as e:
        print(f"    photo check unavailable ({str(e)[:80]})")
        return None


def beauty_score(cfg, path, subject):
    """Grok vision rates the photo 0-10 for a high-end travel Instagram page (0 = wrong subject).
    Returns None when the check can't run."""
    if not os.environ.get("XAI_API_KEY"):
        return None
    from . import grok
    with open(path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    try:
        r = requests.post(f"{grok.API}/chat/completions", headers=grok._headers(), timeout=120, json={
            "model": cfg.get("models", {}).get("vision", "grok-4.3"), "temperature": 0,
            "messages": [{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}", "detail": "low"}},
                {"type": "text", "text":
                    f"Rate this photo of {subject} from 0 to 10 for a high-end travel Instagram page "
                    "that only posts breathtaking, professional-looking photos. 10 = stunning, sharp, "
                    f"great light and colour, the place is the hero. Give 0 if it is not {subject}, or is a map, "
                    "drawing, satellite image, black-and-white, has text or a watermark. Give 4 or less if it "
                    "is dull, hazy, dark, tilted, a plain sky, or a person, car or road is the main subject. "
                    "Reply with the number only."}]}]})
        r.raise_for_status()
        m = re.search(r"\d+", r.json()["choices"][0]["message"]["content"])
        return int(m.group(0)) if m else None
    except Exception as e:
        print(f"    photo rating unavailable ({str(e)[:80]})")
        return None


def _shrink(path, max_side=2560):
    from PIL import Image
    im = Image.open(path).convert("RGB")
    if max(im.size) > max_side:
        im.thumbnail((max_side, max_side))
    im.save(path, "JPEG", quality=92)
    return path


def find(cfg, query, path, subject=None, ai_prompt=None, aspect="3:4", used=None, tries=4, wiki_title=None,
         ai_fallback=True, context=""):
    """Best real photo for `query`; falls back to a camera-style Grok picture.
    wiki_title: exact Wikipedia article to take the main photo from (default: the query)."""
    subject = subject or query
    used = used if used is not None else set()
    searches = [(wikipedia_lead, t) for t in dict.fromkeys(x for x in (wiki_title, query) if x)]
    seen, checked = set(), 0
    for fn, q in searches + [(commons, query), (pexels, query)]:  # one source at a time, best first
        if checked >= tries:
            break
        try:
            cands = [c for c in fn(q) if c["url"] not in used and c["url"] not in seen]
        except Exception as e:
            print(f"    {fn.__name__} search failed for '{q}': {str(e)[:80]}")
            continue
        for c in cands:
            if checked >= tries:
                break
            seen.add(c["url"])
            try:
                urls = [c["url"]] + c.get("alts", [])
                for k, u in enumerate(urls):
                    try:
                        _shrink(_download(u, path, (0,) if k < len(urls) - 1 else (0, 4, 10)))
                        break
                    except Exception:
                        if k == len(c.get("alts", [])):
                            raise
            except Exception as e:
                print(f"    download failed ({c['source']}): {str(e)[:80]}")
                continue
            checked += 1
            ok = looks_right(cfg, path, subject, context)
            if ok is False or (ok is None and not ai_fallback):
                print(f"    rejected {c['source']} photo for '{subject}': {c['title'][:70]}")
                continue
            used.add(c["url"])
            print(f"    photo for '{subject}': {c['source']} {c['page'] or c['url']}")
            return {"path": path, **c}
    if not ai_fallback:
        # Owner, 2026-12-16: a photo that doesn't match the line is worse than none. Keep the map.
        raise RuntimeError(f"no real photo of '{subject}' matched; keeping the map")
    from . import grok
    prompt = f"{ai_prompt or subject}. {CAMERA}"
    grok.image(cfg["models"]["image"], prompt, path, aspect_ratio=aspect)
    print(f"    photo for '{subject}': no real photo passed, made a camera-style picture")
    return {"path": path, "source": "AI", "credit": "", "url": "", "title": subject}


def credits_line(found):
    names = []
    for f in found:
        if f and f.get("credit") and f["credit"] not in names:
            names.append(f["credit"])
    return ("Photos: " + "; ".join(names)) if names else ""
