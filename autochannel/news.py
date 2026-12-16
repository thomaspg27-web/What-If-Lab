"""Trends news desk: scans free world news and Earth-event feeds, scores every story
for how much it could affect the planet, and hands the best ones to the Trend Scout.

Sources (all free, no keys):
  - News channels: the newest videos from free world-news YouTube channels (RSS)
  - News sites: world, science and environment RSS feeds
  - Earth monitors: USGS earthquakes, NASA EONET (fires, storms, volcanoes, ice),
    GDACS disaster alerts, NOAA space weather alerts

  python -m autochannel.news     # print today's scored board
"""
import datetime as dt
import json
import os
import re
import xml.etree.ElementTree as ET

import requests

UA = {"User-Agent": "WhatIfLab-news/1.0"}
YT = "https://www.youtube.com/feeds/videos.xml?channel_id="

NEWS_CHANNELS = {  # free 24/7 world news channels on YouTube
    "Al Jazeera English": "UCNye-wNBqNL5ZzHSJj3l8Bg",
    "DW News": "UCknLrEdhRCp1aegoMqRaCZg",
    "France 24 English": "UCQfwfsi5VrQ8yKZ-UWmAEFg",
    "Sky News": "UCoMdktPbSTixAyNGwb-UYkQ",
    "WION": "UC_gUM8rL-Lrg6O3adPW9K1g",
    "ABC News Australia": "UCVgO39Bk5sMo66-6o6Spn6Q",
    "NBC News": "UCeY0bbntWzzVIaj2z3QigXg",
    "CBS News": "UC8p1vwvWtl6T73JiExfWs1g",
}
RSS = {
    "BBC World": "https://feeds.bbci.co.uk/news/world/rss.xml",
    "BBC Science": "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml",
    "Al Jazeera": "https://www.aljazeera.com/xml/rss/all.xml",
    "NPR World": "https://feeds.npr.org/1004/rss.xml",
    "DW": "https://rss.dw.com/rdf/rss-en-all",
    "Guardian World": "https://www.theguardian.com/world/rss",
    "Guardian Environment": "https://www.theguardian.com/environment/rss",
    "NASA": "https://www.nasa.gov/news-release/feed/",
    "ScienceDaily Earth": "https://www.sciencedaily.com/rss/earth_climate.xml",
    "Phys.org Earth": "https://phys.org/rss-feed/earth-news/",
    "GDACS alerts": "https://www.gdacs.org/xml/rss.xml",
}
USGS = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_week.geojson"
EONET = "https://eonet.gsfc.nasa.gov/api/v3/events?status=open&days=10"
SWPC = "https://services.swpc.noaa.gov/products/alerts.json"

# How strongly a word suggests "this changes the planet". Summed, then capped.
EARTH = {
    "earthquake": 5, "quake": 5, "tsunami": 9, "volcano": 8, "eruption": 8, "erupt": 8, "lava": 6,
    "hurricane": 7, "typhoon": 7, "cyclone": 7, "tornado": 5, "storm": 3, "flood": 5, "drought": 5,
    "wildfire": 6, "heatwave": 6, "heat wave": 6, "record heat": 7, "hottest": 6, "coldest": 5,
    "glacier": 6, "ice sheet": 8, "antarctic": 6, "arctic": 6, "greenland": 5, "permafrost": 6,
    "sea level": 7, "ocean": 3, "current": 2, "amoc": 9, "gulf stream": 8, "el nino": 6, "el niño": 6,
    "la nina": 6, "la niña": 6, "climate": 3, "emissions": 2, "carbon": 2, "methane": 4, "ozone": 6,
    "asteroid": 8, "meteor": 6, "comet": 5, "solar storm": 8, "geomagnetic": 7, "solar flare": 7,
    "aurora": 5, "sun": 1, "eclipse": 5, "moon": 3, "magnetic field": 8, "pole": 3, "core": 3,
    "satellite": 2, "space": 2, "nasa": 2, "spacex": 2, "rocket": 2, "launch": 1,
    "species": 3, "extinct": 6, "coral": 5, "reef": 4, "rainforest": 5, "amazon": 3, "deforest": 5,
    "landslide": 5, "sinkhole": 6, "avalanche": 4, "dust storm": 5, "sandstorm": 5, "hail": 3,
    "blackout": 4, "dam": 3, "river": 2, "lake": 2, "dried up": 6, "record": 2, "discover": 3,
    "fossil": 3, "dinosaur": 4, "crater": 5, "deep sea": 5, "trench": 4, "plate": 3, "fault": 4,
}
# Stories YouTube won't let us joke about, or that are politics: kept off the What If board.
AVOID = ["election", "president", "minister", "parliament", "senate", "congress", "trump", "biden",
         "war ", "warfare", "missile", "airstrike", "hostage", "shooting", "killed", "murder", "terror",
         "vaccine", "covid", "court", "trial", "sanction", "tariff", "gaza", "ukraine", "israel", "russia"]
REGIONS = ["Japan", "Indonesia", "Philippines", "China", "India", "Pakistan", "Iceland", "Italy",
           "Greece", "Turkey", "Chile", "Peru", "Mexico", "Hawaii", "Alaska", "California", "Texas",
           "Florida", "Canada", "Brazil", "Australia", "New Zealand", "Antarctica", "Greenland",
           "Arctic", "Pacific", "Atlantic", "Indian Ocean", "Africa", "Europe", "Sahara", "Amazon",
           "Himalaya", "Siberia", "Caribbean", "Bangladesh", "Vietnam", "Taiwan", "Spain", "UK",
           "Norway", "Kenya", "Ethiopia", "Congo", "Madagascar", "Tonga", "Papua New Guinea"]


COORDS = {"Japan": (36, 138), "Indonesia": (-2, 118), "Philippines": (13, 122), "China": (35, 104),
          "India": (21, 78), "Pakistan": (30, 70), "Iceland": (65, -19), "Italy": (42, 12), "Greece": (39, 22),
          "Turkey": (39, 35), "Chile": (-33, -71), "Peru": (-10, -76), "Mexico": (23, -102), "Hawaii": (20, -156),
          "Alaska": (64, -150), "California": (37, -120), "Texas": (31, -99), "Florida": (28, -82),
          "Canada": (56, -106), "Brazil": (-10, -52), "Australia": (-25, 134), "New Zealand": (-41, 174),
          "Antarctica": (-80, 0), "Greenland": (72, -40), "Arctic": (80, 0), "Pacific": (0, -160),
          "Atlantic": (20, -40), "Indian Ocean": (-20, 80), "Africa": (2, 20), "Europe": (50, 10),
          "Sahara": (23, 13), "Amazon": (-4, -62), "Himalaya": (28, 86), "Siberia": (62, 100),
          "Caribbean": (15, -75), "Bangladesh": (24, 90), "Vietnam": (16, 107), "Taiwan": (24, 121),
          "Spain": (40, -4), "UK": (54, -2), "Norway": (62, 10), "Kenya": (0, 38), "Ethiopia": (9, 40),
          "Congo": (-2, 23), "Madagascar": (-19, 47), "Tonga": (-21, -175), "Papua New Guinea": (-6, 147)}


def _get(url, timeout=20):
    r = requests.get(url, headers=UA, timeout=timeout)
    r.raise_for_status()
    return r


def _strip(s):
    return re.sub(r"<[^>]+>", " ", s or "").replace("&amp;", "&").strip()


def _rss(name, url, kind):
    root = ET.fromstring(_get(url).content)
    out = []
    for it in root.iter():
        tag = it.tag.split("}")[-1]
        if tag not in ("item", "entry"):
            continue
        f = {c.tag.split("}")[-1]: c for c in it}
        title = _strip(f["title"].text if "title" in f else "")
        desc = ""
        for k in ("description", "summary", "group"):
            if k in f:
                desc = _strip(" ".join(f[k].itertext()))
                break
        link = f["link"].text if "link" in f and f["link"].text else (f["link"].get("href") if "link" in f else "")
        when = next((f[k].text for k in ("pubDate", "published", "updated", "date") if k in f), "")
        if title:
            out.append({"title": title, "text": desc[:400], "source": name, "kind": kind,
                        "link": link or "", "when": when or ""})
    return out[:25]


def _usgs():
    out = []
    for f in _get(USGS).json()["features"]:
        p = f["properties"]
        lon, lat = f["geometry"]["coordinates"][:2]
        mag = p.get("mag") or 0
        out.append({"title": f"M{mag:.1f} earthquake, {p.get('place', '')}", "text": "tsunami alert" if p.get("tsunami") else "",
                    "source": "USGS", "kind": "monitor", "link": p.get("url", ""), "lat": lat, "lon": lon,
                    "when": dt.datetime.fromtimestamp(p["time"] / 1000, dt.timezone.utc).isoformat(),
                    "boost": max(0, (mag - 4.5) * 4) + (6 if p.get("tsunami") else 0)})
    return out


def _eonet():
    out = []
    for e in _get(EONET).json().get("events", []):
        cat = ", ".join(c["title"] for c in e.get("categories", []))
        g = (e.get("geometry") or [{}])[-1]
        c = g.get("coordinates") or [None, None]
        while isinstance(c[0], list):
            c = c[0]
        out.append({"title": f"{e['title']} ({cat})", "text": cat, "source": "NASA EONET", "kind": "monitor",
                    "link": (e.get("sources") or [{}])[0].get("url", ""), "lon": c[0], "lat": c[1],
                    "when": g.get("date", ""), "boost": 3 if "Volcano" in cat or "Severe" in cat else 1})
    return out


def _swpc():
    out = []
    for a in _get(SWPC).json()[:15]:
        msg = a.get("message", "")
        m = re.search(r"(WARNING|ALERT|WATCH): ([^\r\n]+)", msg)
        if m and ("Geomagnetic" in msg or "Radio" in msg or "Proton" in msg):
            k = re.search(r"K-index of (\d)", msg)
            out.append({"title": "Space weather " + m.group(1).lower() + ": " + m.group(2).strip(),
                        "text": "solar storm geomagnetic", "source": "NOAA SWPC", "kind": "monitor",
                        "link": "https://www.swpc.noaa.gov/", "when": a.get("issue_datetime", ""),
                        "boost": (int(k.group(1)) - 4) * 3 if k else 0})
    return out


def score(item):
    t = (item["title"] + " " + item.get("text", "")).lower()
    s = sum(w for k, w in EARTH.items() if k in t)
    s = min(s, 24) + item.get("boost", 0)
    if "gdacs" in item["source"].lower():
        s += 6 if "red" in t else 3 if "orange" in t else 0
    avoid = [a.strip() for a in AVOID if a in t]
    region = next((r for r in REGIONS if r.lower() in t), "")
    return round(s, 1), avoid, region


def _cluster(items):
    """Merge stories that several outlets cover; coverage counts toward the score."""
    def key(t):
        return {w for w in re.findall(r"[a-z]{5,}", t.lower())}
    groups = []
    for it in items:
        k = key(it["title"])
        for g in groups:
            if len(k & g["_k"]) >= 3:
                g["sources"].add(it["source"])
                g["_k"] |= k
                break
        else:
            groups.append({**it, "sources": {it["source"]}, "_k": k})
    for g in groups:
        g["score"] = round(g["score"] + min(8, 2 * (len(g["sources"]) - 1)), 1)
        g["sources"] = sorted(g["sources"])
        g.pop("_k")
    return groups


def scan(cfg=None, log=print):
    """Pull every source, score, cluster. Returns (top stories, per-source counts)."""
    cfg = (cfg or {}).get("news", {})
    items, counts = [], {}
    jobs = [(n, lambda n=n, c=c: _rss(n, YT + c, "news channel")) for n, c in NEWS_CHANNELS.items()]
    jobs += [(n, lambda n=n, u=u: _rss(n, u, "monitor" if n.startswith("GDACS") else "news site")) for n, u in RSS.items()]
    jobs += [("USGS", _usgs), ("NASA EONET", _eonet), ("NOAA SWPC", _swpc)]
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(8) as ex:
        futs = {n: ex.submit(f) for n, f in jobs}
        for n, fut in futs.items():
            try:
                got = fut.result()
                counts[n] = len(got)
                items += got
            except Exception as e:
                counts[n] = f"failed: {str(e)[:60]}"
    for it in items:
        it["score"], it["avoid"], it["region"] = score(it)
        if it.get("lat") is None and it["region"] in COORDS:
            it["lat"], it["lon"] = COORDS[it["region"]]
    usable = [i for i in items if i["score"] >= cfg.get("min_score", 5) and not i["avoid"]]
    board = sorted(_cluster(usable), key=lambda g: -g["score"])[:int(cfg.get("top", 15))]
    ok = sum(1 for v in counts.values() if isinstance(v, int))
    log(f"News desk: {len(items)} stories from {ok}/{len(counts)} sources, {len(board)} could change the planet")
    return board, counts


def board_text(board):
    lines = []
    for i, g in enumerate(board, 1):
        where = f" [{g['region']}]" if g.get("region") else ""
        lines.append(f"{i}. ({g['score']}) {g['title']}{where} - {', '.join(g['sources'])}")
    return "\n".join(lines)


def today(cfg=None, log=print, force=False):
    """Once a day, cached in state/news-YYYY-MM-DD.json."""
    os.makedirs("state", exist_ok=True)
    path = f"state/news-{dt.date.today().isoformat()}.json"
    if os.path.exists(path) and not force:
        d = json.load(open(path))
        return d["board"], d["counts"]
    board, counts = scan(cfg, log)
    json.dump({"board": board, "counts": counts}, open(path, "w"), indent=1)
    for old in sorted(f for f in os.listdir("state") if f.startswith("news-"))[:-7]:
        os.remove(os.path.join("state", old))
    return board, counts


if __name__ == "__main__":
    b, c = scan()
    print(json.dumps(c, indent=1))
    print(board_text(b))
