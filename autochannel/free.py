"""$0 building blocks: free neural voice (edge-tts) and free stock video (Pexels API)."""
import asyncio
import os
import random

import requests


# ---------------- Voice (Microsoft Edge read-aloud voices, free) ----------------
def tts(text, path, voice="en-US-AndrewMultilingualNeural", rate="+8%"):
    """Writes MP3 and returns word timings [(word, start, end), ...] in seconds."""
    import edge_tts

    async def go():
        comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
        words = []
        with open(path, "wb") as f:
            async for chunk in comm.stream():
                if chunk["type"] == "audio":
                    f.write(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    start = chunk["offset"] / 1e7          # 100-nanosecond units
                    words.append((chunk["text"], start, start + chunk["duration"] / 1e7))
        return words

    return asyncio.run(go())


# ---------------- Stock footage (Pexels, free API key) ----------------
def stock_clip(query, path, used, min_seconds=4):
    """Download a portrait HD clip for the query. `used` is a set of clip ids to avoid repeats."""
    key = os.environ.get("PEXELS_API_KEY")
    if not key:
        raise RuntimeError("PEXELS_API_KEY is not set")
    for q in (query, " ".join(query.split()[:2]), "space"):
        r = requests.get("https://api.pexels.com/videos/search", headers={"Authorization": key},
                         params={"query": q, "orientation": "portrait", "per_page": 15, "size": "medium"},
                         timeout=60)
        r.raise_for_status()
        vids = [v for v in r.json().get("videos", [])
                if v["id"] not in used and v.get("duration", 0) >= min_seconds]
        if not vids:
            continue
        vid = random.choice(vids[:8])
        files = [f for f in vid["video_files"]
                 if f.get("height") and f.get("width") and f["height"] >= f["width"] and f["height"] <= 2560]
        if not files:
            continue
        best = max(files, key=lambda f: f["height"])
        with requests.get(best["link"], stream=True, timeout=300) as dl:
            dl.raise_for_status()
            with open(path, "wb") as f:
                for part in dl.iter_content(1 << 20):
                    f.write(part)
        used.add(vid["id"])
        return path
    raise RuntimeError(f"No stock clip found for '{query}'")
