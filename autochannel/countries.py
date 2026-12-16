"""World fact database: one file per country in data/countries/<slug>.json.

Each file keeps growing:
  facts   surprising facts (seeded by Claude, then added by the Trends research step)
  news    stories from the news desk that mention the country
  videos  scripts and videos made about it

Trends calls update_from_news() on every scan and research() to add new facts to the
countries with the fewest. Facts from research are marked verified=false until a script
using them passes the fact checker.
"""
import datetime as dt
import glob
import json
import os
import re

DIR = os.path.join("data", "countries")
ALIASES = {"United States": ["U.S.", "USA", "America", "Alaska", "Hawaii", "California", "Texas", "Florida"],
           "United Kingdom": ["UK", "Britain", "England", "Scotland", "Wales"],
           "DR Congo": ["Democratic Republic of Congo", "DRC", "Kinshasa"],
           "Ivory Coast": ["Cote d'Ivoire", "Côte d'Ivoire"], "Czechia": ["Czech Republic"],
           "Turkey": ["Turkiye", "Türkiye"], "Myanmar": ["Burma"], "Eswatini": ["Swaziland"],
           "Timor-Leste": ["East Timor"], "Cabo Verde": ["Cape Verde"], "South Korea": ["Seoul"],
           "North Korea": ["Pyongyang"], "Denmark": ["Greenland"]}


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _today():
    return dt.date.today().isoformat()


def load_all():
    out = {}
    for f in glob.glob(os.path.join(DIR, "*.json")):
        d = json.load(open(f))
        out[d["country"]] = d
    return out


def save(d):
    os.makedirs(DIR, exist_ok=True)
    with open(os.path.join(DIR, slug(d["country"]) + ".json"), "w") as f:
        json.dump(d, f, indent=1, ensure_ascii=False)


def new(country, continent):
    return {"country": country, "continent": continent, "facts": [], "news": [], "videos": []}


def add_fact(d, fact, source="", added_by="claude", verified=True):
    if any(fact.strip().lower()[:60] == x["fact"].strip().lower()[:60] for x in d["facts"]):
        return False
    d["facts"].append({"fact": fact.strip(), "source": source, "added": _today(), "by": added_by,
                       "verified": verified, "used_in": []})
    return True


def _patterns(db):
    pats = []
    for c in db:
        names = [c] + ALIASES.get(c, [])
        if c == "Guinea":
            pats.append((c, re.compile(r"\bGuinea\b(?![- ]Bissau)(?<!New Guinea)(?<!Equatorial Guinea)")))
            continue
        if c in ("Niger", "Georgia", "Jordan", "Chad"):  # avoid Nigeria, US state, names
            pats.append((c, re.compile(r"\b" + c + r"\b(?!ia)")))
            continue
        pats.append((c, re.compile(r"\b(" + "|".join(re.escape(n) for n in names) + r")\b")))
    return pats


def update_from_news(board, items=None):
    """File every news-desk story under the countries it mentions. Returns how many were added."""
    db = load_all()
    if not db:
        return 0
    pats = _patterns(db)
    added = 0
    for g in list(board) + list(items or []):
        text = g.get("title", "") + " " + g.get("text", "")
        for c, p in pats:
            if p.search(text):
                d = db[c]
                if any(n["title"] == g["title"] for n in d["news"]):
                    continue
                d["news"].append({"title": g["title"], "date": _today(), "score": g.get("score"),
                                  "sources": g.get("sources") or [g.get("source")], "link": g.get("link", "")})
                d["news"] = d["news"][-40:]
                d["_dirty"] = True
                added += 1
    for d in db.values():
        if d.pop("_dirty", False):
            save(d)
    return added


def research(cfg, n=3, log=print):
    """Grok (with web search) adds 2 new sourced facts to the n countries with the fewest facts."""
    if not os.environ.get("XAI_API_KEY"):
        return 0
    import requests
    from . import grok
    from .scout import _responses_text
    db = load_all()
    picks = sorted(db.values(), key=lambda d: (len(d["facts"]), d["country"]))[:n]
    added = 0
    for d in picks:
        known = "\n".join("- " + f["fact"] for f in d["facts"])
        prompt = (f"Find 2 surprising, true, little-known facts about {d['country']} that would make a great "
                  "45-second educational video: geography, nature, the planet, history, science or culture. "
                  "No politics, wars, crime or living people. Not these:\n" + known +
                  '\nVerify each with a reliable source. Return JSON only: {"facts": [{"fact": "one sentence", "source": "https://..."}]}')
        try:
            r = requests.post(f"{grok.API}/responses", headers=grok._headers(), timeout=300,
                              json={"model": cfg["models"].get("scout", "grok-4.7"), "input": prompt,
                                    "tools": [{"type": "web_search"}]})
            r.raise_for_status()
            text = _responses_text(r.json())
            facts = json.loads(re.search(r"\{.*\}", text, re.S).group(0))["facts"]
        except Exception as e:
            log(f"    research {d['country']} skipped: {str(e)[:80]}")
            continue
        for f in facts[:2]:
            src = f.get("source", "")
            if f.get("fact") and src.startswith("https://") and add_fact(d, f["fact"], src, "trends-research", False):
                added += 1
        save(d)
    return added


def note_video(country, title, path, status="script"):
    db = load_all()
    d = db.get(country)
    if not d:
        return
    if not any(v["title"] == title for v in d["videos"]):
        d["videos"].append({"title": title, "file": path, "status": status, "date": _today()})
        save(d)


def stats():
    db = load_all()
    return {"countries": len(db), "facts": sum(len(d["facts"]) for d in db.values()),
            "news": sum(len(d["news"]) for d in db.values()), "videos": sum(len(d["videos"]) for d in db.values())}
